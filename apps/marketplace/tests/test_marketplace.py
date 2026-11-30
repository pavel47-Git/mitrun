import io
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.finance.models import LedgerEntry
from apps.marketplace import services
from apps.marketplace.models import CartItem, Category, Order, Product, Shop
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment, retry_payment
from apps.professional_profiles.models import SellerProfile
from apps.reviews.models import Review

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-marketplace-")


def image_file(name="photo.jpg", size=(900, 600), color=(184, 255, 79)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def make_seller(username="vendeur", shop_name="Douala Running Store"):
    seller = User.objects.create_user(username, f"{username}@example.com", PASSWORD)
    SellerProfile.objects.create(user=seller, business_name=shop_name)
    shop = Shop.objects.create(owner=seller, name=shop_name, city="Douala", phone="657 31 88 72")
    return seller, shop


def make_product(shop, **extra):
    data = {
        "name": "Chaussures de running taille 42",
        "category": Category.objects.get(slug="chaussures-de-running"),
        "condition": Product.Condition.NEW,
        "description": "Amorti léger, idéales pour la route.",
        "price": 25000,
        "stock": 5,
        "photo": image_file(),
    }
    data.update(extra)
    return Product.objects.create(shop=shop, **data)


def pay(order, outcome="success"):
    order.refresh_from_db()
    choose_method(order.payment, "mtn", "657318872")
    complete_payment(order.payment, outcome)
    order.refresh_from_db()
    return order


def place(buyer, product, quantity=1, **extra):
    data = {"address": "Rue 1.234, Bonamoussadi", "city": "Douala", "phone": "699 00 00 00", "note": ""}
    data.update(extra)
    return services.place_order(buyer=buyer, shop=product.shop, lines=[(product, quantity)], **data)


class MarketplaceTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.seller, self.shop = make_seller()
        self.buyer = User.objects.create_user("acheteur", "acheteur@example.com", PASSWORD)
        self.product = make_product(self.shop)


@override_settings(MEDIA_ROOT=MEDIA)
class CatalogTests(MarketplaceTestCase):
    def test_46_categories_with_other(self):
        self.assertEqual(Category.objects.count(), 46)
        self.assertEqual(list(Category.objects.filter(is_other=True).values_list("name", flat=True)), ["Autre"])

    def test_shop_slugs_are_unique(self):
        _, other = make_seller("vendeur2", "Douala Running Store")
        self.assertNotEqual(other.slug, self.shop.slug)
        self.assertTrue(other.slug.startswith("douala-running-store"))

    def test_hidden_closed_or_suspended_products_are_not_visible(self):
        self.assertTrue(services.is_purchasable(self.product))
        Product.objects.filter(pk=self.product.pk).update(is_visible=False)
        self.assertFalse(services.is_purchasable(self.product))
        Product.objects.filter(pk=self.product.pk).update(is_visible=True)
        Shop.objects.filter(pk=self.shop.pk).update(is_active=False)
        self.assertFalse(services.is_purchasable(self.product))
        Shop.objects.filter(pk=self.shop.pk).update(is_active=True)
        SellerProfile.objects.filter(user=self.seller).update(is_active=False)
        self.assertFalse(services.is_purchasable(self.product))

    def test_list_search_and_category_filter(self):
        make_product(self.shop, name="Ballon de basket taille 7", category=Category.objects.get(slug="ballons-de-basket"))
        response = self.client.get(reverse("marketplace:product_list"), {"q": "basket"})
        self.assertContains(response, "Ballon de basket taille 7")
        self.assertNotContains(response, "Chaussures de running taille 42")
        response = self.client.get(reverse("marketplace:product_list"), {"categorie": "chaussures-de-running"})
        self.assertContains(response, "Chaussures de running taille 42")
        self.assertNotContains(response, "Ballon de basket taille 7")

    def test_card_shows_out_of_stock_in_red(self):
        Product.objects.filter(pk=self.product.pk).update(stock=0)
        response = self.client.get(reverse("marketplace:product_list"))
        self.assertContains(response, "product-card__out")
        self.assertContains(response, "Rupture de stock")

    def test_product_page_and_owner_only_when_hidden(self):
        response = self.client.get(self.product.get_absolute_url())
        self.assertContains(response, "Acheter maintenant")
        self.assertContains(response, "5 en stock")
        Product.objects.filter(pk=self.product.pk).update(is_visible=False)
        self.assertEqual(self.client.get(self.product.get_absolute_url()).status_code, 404)
        self.client.force_login(self.seller)
        self.assertContains(self.client.get(self.product.get_absolute_url()), "Produit masqué")

    def test_shop_page(self):
        response = self.client.get(self.shop.get_absolute_url())
        self.assertContains(response, "Douala Running Store")
        self.assertContains(response, "Chaussures de running taille 42")

    def test_product_review_is_accepted(self):
        self.client.force_login(self.buyer)
        url = reverse("reviews:submit", args=[Review.Target.PRODUCT, self.product.pk])
        self.client.post(url, {"rating": 4, "comment": "Très confortables."})
        review = Review.objects.get()
        self.assertEqual((review.pro, review.target_type), (self.seller, "product"))


@override_settings(MEDIA_ROOT=MEDIA)
class CartTests(MarketplaceTestCase):
    def test_add_accumulates_and_respects_stock(self):
        services.add_to_cart(self.buyer, self.product, 3)
        item = services.add_to_cart(self.buyer, self.product, 4)
        self.assertEqual(item.quantity, 5)
        with self.assertRaises(services.ShopError):
            services.add_to_cart(self.buyer, self.product, 1)

    def test_cannot_buy_own_or_out_of_stock_product(self):
        with self.assertRaises(services.ShopError):
            services.add_to_cart(self.seller, self.product)
        Product.objects.filter(pk=self.product.pk).update(stock=0)
        self.product.refresh_from_db()
        with self.assertRaises(services.ShopError):
            services.add_to_cart(self.buyer, self.product)

    def test_ajax_add_returns_count_and_visitor_gets_login(self):
        url = reverse("marketplace:cart_add", args=[self.product.pk])
        response = self.client.post(url, {"quantity": 1}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 401)
        self.assertIn("login_url", response.json())
        self.client.force_login(self.buyer)
        response = self.client.post(url, {"quantity": 2}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json()["count"], 2)
        self.assertContains(self.client.get(reverse("core:home")), 'data-cart-badge')

    def test_cart_is_grouped_by_shop_and_preview_renders(self):
        _, other_shop = make_seller("vendeur2", "Yaoundé Fitness")
        other = make_product(other_shop, name="Haltères 2 × 10 kg", category=Category.objects.get(slug="poids-et-halteres"))
        services.add_to_cart(self.buyer, self.product, 1)
        services.add_to_cart(self.buyer, other, 2)
        groups = services.group_by_shop(list(services.cart_lines(self.buyer)))
        self.assertEqual(len(groups), 2)
        self.assertEqual(sorted(group["subtotal"] for group in groups), [25000, 50000])
        self.client.force_login(self.buyer)
        preview = self.client.get(reverse("marketplace:cart_preview"))
        self.assertContains(preview, "Voir tout le panier")
        self.assertContains(preview, "2 boutiques")
        page = self.client.get(reverse("marketplace:cart"))
        self.assertContains(page, "Commander chez Douala Running Store")
        self.assertContains(page, "Commander chez Yaoundé Fitness")

    def test_update_and_remove_lines(self):
        item = services.add_to_cart(self.buyer, self.product, 1)
        self.client.force_login(self.buyer)
        self.client.post(reverse("marketplace:cart_update", args=[item.pk]), {"quantity": 9})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 5)
        self.client.post(reverse("marketplace:cart_update", args=[item.pk]), {"quantity": 0})
        self.assertFalse(CartItem.objects.exists())


@override_settings(MEDIA_ROOT=MEDIA, MITRUN_PAYMENT_SIMULATION=True)
class OrderTests(MarketplaceTestCase):
    def test_order_reserves_stock_and_creates_payment(self):
        order = place(self.buyer, self.product, 2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual((order.total, order.status), (50000, Order.Status.PENDING))
        self.assertEqual((order.payment.beneficiary, order.payment.activity, order.payment.amount), (self.seller, "seller", 50000))

    def test_order_rules(self):
        with self.assertRaises(services.ShopError):
            place(self.seller, self.product)
        with self.assertRaises(services.ShopError):
            place(self.buyer, self.product, 6)
        _, other_shop = make_seller("vendeur2", "Yaoundé Fitness")
        other = make_product(other_shop)
        with self.assertRaises(services.ShopError):
            services.place_order(buyer=self.buyer, shop=self.shop, lines=[(self.product, 1), (other, 1)],
                                 address="x", city="Douala", phone="699000000")

    def test_payment_success_marks_paid_and_first_sales_are_free(self):
        order = pay(place(self.buyer, self.product, 1))
        self.assertEqual(order.status, Order.Status.PAID)
        self.product.refresh_from_db()
        self.assertEqual(self.product.sold_count, 1)
        self.assertTrue(Notification.objects.filter(recipient=self.seller, kind="order_received").exists())
        entry = LedgerEntry.objects.get(payment=order.payment)
        self.assertTrue(entry.franchise_applied)
        self.assertEqual(entry.commission, 0)

    def test_commission_after_ten_sales(self):
        Product.objects.filter(pk=self.product.pk).update(stock=100)
        self.product.refresh_from_db()
        for _ in range(10):
            pay(place(self.buyer, self.product, 1))
        eleventh = pay(place(self.buyer, self.product, 1))
        entry = LedgerEntry.objects.get(payment=eleventh.payment)
        self.assertFalse(entry.franchise_applied)
        self.assertEqual(entry.commission, 1250)
        self.assertEqual(services.franchise_left(self.seller), 0)

    def test_cancelled_payment_releases_stock(self):
        order = place(self.buyer, self.product, 2)
        choose_method(order.payment, "card")
        complete_payment(order.payment, "cancel")
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual((order.status, self.product.stock), (Order.Status.CANCELLED, 5))

    def test_unpaid_orders_expire_after_30_minutes(self):
        order = place(self.buyer, self.product, 2)
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(minutes=31))
        self.assertEqual(services.release_expired_orders(), 1)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual((order.status, order.cancelled_by, self.product.stock), (Order.Status.CANCELLED, "system", 5))
        self.assertEqual(order.payment.__class__.objects.get(pk=order.payment_id).status, Payment.Status.CANCELLED)

    def test_retry_after_failure_still_activates_the_order(self):
        order = place(self.buyer, self.product, 1)
        choose_method(order.payment, "mtn", "657318872")
        complete_payment(order.payment, "failure")
        order.payment.refresh_from_db()
        new_payment = retry_payment(order.payment)
        order.refresh_from_db()
        self.assertEqual(order.payment_id, new_payment.pk)
        order = pay(order)
        self.assertEqual(order.status, Order.Status.PAID)

    def test_buyer_cancels_paid_order_and_is_refunded(self):
        order = pay(place(self.buyer, self.product, 2))
        services.buyer_cancel(order, self.buyer, "Erreur de taille")
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REFUNDED)
        self.assertEqual((self.product.stock, self.product.sold_count), (5, 0))
        self.assertEqual(order.payment.status, Payment.Status.REFUNDED)
        self.assertTrue(Notification.objects.filter(recipient=self.seller, kind="order_cancelled").exists())

    def test_no_cancellation_or_return_after_shipping(self):
        order = pay(place(self.buyer, self.product, 1))
        services.ship(order, self.seller, "Agence Touristique Express, colis 4521")
        self.assertTrue(Notification.objects.filter(recipient=self.buyer, kind="order_shipped").exists())
        with self.assertRaises(services.ShopError):
            services.buyer_cancel(order, self.buyer)
        with self.assertRaises(services.ShopError):
            services.seller_cancel(order, self.seller, "Trop tard")
        services.mark_delivered(order, self.buyer)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DELIVERED)
        self.assertTrue(Notification.objects.filter(recipient=self.seller, kind="order_delivered").exists())

    def test_seller_cancel_needs_a_reason_and_refunds(self):
        order = pay(place(self.buyer, self.product, 1))
        with self.assertRaises(services.ShopError):
            services.seller_cancel(order, self.seller, "  ")
        services.seller_cancel(order, self.seller, "Taille plus disponible")
        order.refresh_from_db()
        self.assertEqual((order.status, order.cancelled_by), (Order.Status.REFUNDED, "seller"))
        self.assertTrue(Notification.objects.filter(recipient=self.buyer, kind="order_cancelled").exists())

    def test_late_payment_on_expired_order_is_refunded(self):
        order = place(self.buyer, self.product, 1)
        choose_method(order.payment, "mtn", "657318872")
        Order.objects.filter(pk=order.pk).update(status=Order.Status.CANCELLED, stock_released=True)
        complete_payment(order.payment, "success")
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.status, Payment.Status.REFUNDED)


@override_settings(MEDIA_ROOT=MEDIA, MITRUN_PAYMENT_SIMULATION=True)
class CheckoutViewTests(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.buyer)
        self.address = {"address": "Rue 1.234, Bonamoussadi", "city": "Douala", "phone": "699 00 00 00", "note": "Après 18 h"}

    def test_buy_now(self):
        url = reverse("marketplace:checkout")
        response = self.client.get(url, {"produit": self.product.pk, "quantite": 2})
        self.assertContains(response, "Payer 50")
        response = self.client.post(url, {"produit": self.product.pk, "quantite": 2, **self.address})
        order = Order.objects.get()
        self.assertRedirects(response, reverse("payments:checkout", args=[order.payment.reference]), fetch_redirect_response=False)
        self.assertEqual(order.note, "Après 18 h")

    def test_order_one_shop_from_cart(self):
        services.add_to_cart(self.buyer, self.product, 2)
        self.client.post(reverse("marketplace:checkout"), {"boutique": self.shop.pk, **self.address})
        order = Order.objects.get()
        self.assertEqual((order.total, order.items.get().quantity), (50000, 2))
        self.assertFalse(CartItem.objects.exists())

    def test_order_pages_and_privacy(self):
        order = pay(place(self.buyer, self.product, 1))
        self.assertContains(self.client.get(reverse("marketplace:my_orders")), order.reference)
        self.assertContains(self.client.get(order.get_absolute_url()), "Annuler et être remboursé")
        intruder = User.objects.create_user("intrus", "intrus@example.com", PASSWORD)
        self.client.force_login(intruder)
        self.assertEqual(self.client.get(order.get_absolute_url()).status_code, 404)
        self.client.force_login(self.seller)
        response = self.client.get(reverse("marketplace:orders_received"))
        self.assertContains(response, "Marquer comme expédiée")
        self.client.post(reverse("marketplace:seller_order_action", args=[order.reference, "expedier"]), {"tracking_note": "Colis 4521"})
        order.refresh_from_db()
        self.assertEqual((order.status, order.tracking_note), (Order.Status.SHIPPED, "Colis 4521"))


@override_settings(MEDIA_ROOT=MEDIA)
class SellerTests(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.seller)

    def data(self, **extra):
        data = {
            "name": "Maillot Lions Indomptables",
            "category": Category.objects.get(slug="maillots").pk,
            "condition": Product.Condition.LIKE_NEW,
            "description": "Taille M, porté une fois.",
            "price": 15000,
            "stock": 2,
            "is_visible": "on",
        }
        data.update(extra)
        return data

    def test_seller_pages_are_reserved_to_sellers(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("marketplace:my_products"))
        self.assertRedirects(response, reverse("pro:apply") + "?activite=seller", fetch_redirect_response=False)

    def test_shop_is_created_from_seller_profile(self):
        newcomer = User.objects.create_user("nouveau", "nouveau@example.com", PASSWORD)
        SellerProfile.objects.create(user=newcomer, business_name="Kribi Surf Shop", city="Kribi")
        self.client.force_login(newcomer)
        self.assertRedirects(self.client.get(reverse("marketplace:my_products")), reverse("marketplace:my_shop"))
        self.assertContains(self.client.get(reverse("marketplace:my_shop")), "Kribi Surf Shop")
        self.client.post(reverse("marketplace:my_shop"), {"name": "Kribi Surf Shop", "city": "Kribi", "phone": "677 00 00 00", "is_active": "on"})
        self.assertTrue(Shop.objects.filter(owner=newcomer, slug="kribi-surf-shop").exists())

    def test_create_product_with_square_photos(self):
        response = self.client.post(
            reverse("marketplace:product_create"),
            {**self.data(), "photo": image_file(), "extra_photos": [image_file("a.jpg"), image_file("b.jpg")]},
        )
        self.assertRedirects(response, reverse("marketplace:my_products"))
        product = Product.objects.get(name="Maillot Lions Indomptables")
        self.assertEqual(product.images.count(), 2)
        with Image.open(product.photo.path) as photo:
            self.assertEqual(photo.width, photo.height)

    def test_main_photo_is_required(self):
        response = self.client.post(reverse("marketplace:product_create"), self.data())
        self.assertContains(response, "La photo principale est obligatoire.")

    def test_other_category_needs_precision(self):
        other = Category.objects.get(is_other=True).pk
        response = self.client.post(reverse("marketplace:product_create"), {**self.data(category=other), "photo": image_file()})
        self.assertContains(response, "Précise la catégorie")
        self.client.post(
            reverse("marketplace:product_create"),
            {**self.data(category=other, category_other="Pétanque"), "photo": image_file()},
        )
        self.assertEqual(Product.objects.get(name="Maillot Lions Indomptables").category_label, "Pétanque")

    def test_at_most_eight_extra_photos(self):
        files = [image_file(f"{i}.jpg", size=(200, 200)) for i in range(9)]
        response = self.client.post(reverse("marketplace:product_create"), {**self.data(), "photo": image_file(), "extra_photos": files})
        self.assertContains(response, "8 photos supplémentaires au maximum")

    def test_toggle_visibility_and_edit_is_owner_only(self):
        self.client.post(reverse("marketplace:product_toggle", args=[self.product.pk]))
        self.product.refresh_from_db()
        self.assertFalse(self.product.is_visible)
        other, _ = make_seller("vendeur2", "Autre boutique")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("marketplace:product_edit", args=[self.product.pk])).status_code, 404)
