"""
Boutique, panier et commandes (cahier des charges 7, RG08, RG09, RG11) :
- un produit n'est achetable que s'il est visible, en stock, et vendu par une
  boutique ouverte dont le vendeur est actif ; on n'achète pas chez soi ;
- le panier est découpé par boutique : une commande = une boutique = un paiement ;
- le stock est réservé à la création de la commande, rendu si elle est annulée
  ou non payée dans les 30 minutes ;
- pas d'annulation ni de retour une fois la commande expédiée ;
- la commission suit la franchise des 10 premières ventes de la boutique.
"""

from datetime import timedelta

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Exists, F, OuterRef, Sum
from django.urls import reverse
from django.utils import timezone

from apps.finance.commission import prior_sales
from apps.finance.models import BoostSubscription, PlatformSettings
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment
from apps.payments.services import PaymentError, complete_payment, create_payment, refund_payment
from apps.professional_profiles.models import SellerProfile

from .models import CartItem, Order, OrderItem, Product, Shop

UNPAID_HOLD = timedelta(minutes=30)
MAX_QUANTITY = 99
SELLER = "seller"


class ShopError(Exception):
    pass


# --- Catalogue ---------------------------------------------------------------------------


def visible_products():
    """Produits visibles de boutiques ouvertes, tenues par des vendeurs actifs et validés."""
    seller_ok = SellerProfile.objects.filter(user=OuterRef("shop__owner"), is_active=True)
    now = timezone.now()
    boosted = BoostSubscription.objects.filter(
        user=OuterRef("shop__owner"), is_cancelled=False, starts_at__lte=now, ends_at__gt=now
    )
    return (
        Product.objects.filter(is_visible=True, shop__is_active=True, shop__owner__is_active=True)
        .annotate(seller_ok=Exists(seller_ok), is_boosted=Exists(boosted))
        .filter(seller_ok=True)
        .select_related("shop", "category")
        .prefetch_related("images")
    )


def is_purchasable(product: Product) -> bool:
    return visible_products().filter(pk=product.pk).exists()


def shop_is_public(shop: Shop) -> bool:
    return (
        shop.is_active
        and shop.owner.is_active
        and SellerProfile.objects.filter(user=shop.owner_id, is_active=True).exists()
    )


def franchise_left(seller) -> int:
    """Ventes restantes sans commission (démarrage offert de la boutique)."""
    return max(0, PlatformSettings.load().shop_free_sales - prior_sales(seller))


# --- Panier ------------------------------------------------------------------------------------


def cart_lines(user):
    return (
        CartItem.objects.filter(user=user)
        .select_related("product", "product__shop", "product__category")
        .order_by("product__shop__name", "added_at")
    )


def cart_count(user) -> int:
    if not user.is_authenticated:
        return 0
    return CartItem.objects.filter(user=user).aggregate(n=Sum("quantity"))["n"] or 0


def _check_buyable(user, product: Product) -> None:
    if product.shop.owner_id == user.pk:
        raise ShopError("C'est ton propre produit : tu ne peux pas l'acheter.")
    if not is_purchasable(product):
        raise ShopError("Ce produit n'est plus proposé à la vente.")
    if product.stock <= 0:
        raise ShopError("Rupture de stock : ce produit n'est plus disponible.")


def add_to_cart(user, product: Product, quantity: int = 1) -> CartItem:
    """Ajoute au panier (la quantité s'additionne), sans dépasser le stock."""
    _check_buyable(user, product)
    quantity = max(1, int(quantity))
    with transaction.atomic():
        item, created = CartItem.objects.select_for_update().get_or_create(
            user=user, product=product, defaults={"quantity": 1}
        )
        wanted = quantity if created else item.quantity + quantity
        limit = min(product.stock, MAX_QUANTITY)
        if not created and item.quantity >= limit:
            raise ShopError(f"Tu as déjà le stock disponible dans ton panier ({limit}).")
        item.quantity = min(wanted, limit)
        item.save(update_fields=["quantity"])
    return item


def set_quantity(item: CartItem, quantity: int) -> CartItem | None:
    """Nouvelle quantité d'une ligne ; 0 la retire. Renvoie None si la ligne est supprimée."""
    quantity = int(quantity)
    if quantity <= 0:
        item.delete()
        return None
    item.quantity = max(1, min(quantity, item.product.stock or 1, MAX_QUANTITY))
    item.save(update_fields=["quantity"])
    return item


def group_by_shop(lines) -> list[dict]:
    """Découpe le panier par boutique et signale ce qui n'est plus achetable."""
    purchasable = set(visible_products().filter(pk__in=[line.product_id for line in lines]).values_list("pk", flat=True))
    groups: dict[int, dict] = {}
    for line in lines:
        product = line.product
        line.unavailable = product.pk not in purchasable or product.stock <= 0
        line.too_many = not line.unavailable and line.quantity > product.stock
        group = groups.setdefault(
            product.shop_id, {"shop": product.shop, "lines": [], "subtotal": 0, "count": 0, "orderable": True}
        )
        group["lines"].append(line)
        if not line.unavailable:
            group["subtotal"] += line.line_total
            group["count"] += line.quantity
    for group in groups.values():
        group["orderable"] = group["count"] > 0
    return list(groups.values())


# --- Commandes -----------------------------------------------------------------------------------


@transaction.atomic
def place_order(*, buyer, shop: Shop, lines, address: str, city: str, phone: str, note: str = "", from_cart: bool = False) -> Order:
    """
    Crée la commande d'une boutique et son paiement en attente.
    lines : liste de (produit, quantité). Le stock est réservé immédiatement.
    """
    if shop.owner_id == buyer.pk:
        raise ShopError("Tu ne peux pas commander dans ta propre boutique.")
    if not shop_is_public(shop):
        raise ShopError("Cette boutique est fermée pour le moment.")
    wanted: dict[int, int] = {}
    for product, quantity in lines:
        if product.shop_id != shop.pk:
            raise ShopError("Une commande ne concerne qu'une seule boutique.")
        wanted[product.pk] = wanted.get(product.pk, 0) + max(1, int(quantity))
    if not wanted:
        raise ShopError("Ta commande est vide.")

    locked = {p.pk: p for p in Product.objects.select_for_update().filter(pk__in=wanted)}
    purchasable = set(visible_products().filter(pk__in=wanted).values_list("pk", flat=True))
    for pk, quantity in wanted.items():
        product = locked.get(pk)
        if product is None or pk not in purchasable:
            raise ShopError("Un des produits n'est plus proposé à la vente.")
        if quantity > MAX_QUANTITY:
            raise ShopError(f"{MAX_QUANTITY} articles au maximum par produit.")
        if product.stock < quantity:
            if product.stock == 0:
                raise ShopError(f"« {product.name} » est en rupture de stock.")
            raise ShopError(f"Il ne reste que {product.stock} « {product.name} » en stock.")

    total = sum(locked[pk].price * quantity for pk, quantity in wanted.items())
    order = Order.objects.create(
        buyer=buyer, shop=shop, total=total, address=address.strip(), city=city.strip(), phone=phone.strip(), note=note.strip()
    )
    OrderItem.objects.bulk_create(
        [
            OrderItem(order=order, product=locked[pk], name=locked[pk].name, unit_price=locked[pk].price, quantity=quantity)
            for pk, quantity in wanted.items()
        ]
    )
    for pk, quantity in wanted.items():
        Product.objects.filter(pk=pk).update(stock=F("stock") - quantity)

    try:
        payment = create_payment(
            payer=buyer,
            purpose=Payment.Purpose.ORDER,
            amount=total,
            description=f"Commande {order.reference} · {shop.name}",
            beneficiary=shop.owner,
            activity=SELLER,
            target=order,
            return_url=order.get_absolute_url(),
        )
    except PaymentError as error:
        raise ShopError(str(error)) from error
    order.payment = payment
    order.save(update_fields=["payment"])
    if from_cart:
        CartItem.objects.filter(user=buyer, product_id__in=wanted).delete()
    return order


def _release_stock(order: Order) -> None:
    """Rend au stock les articles d'une commande annulée (une seule fois)."""
    if order.stock_released:
        return
    for item in order.items.all():
        if item.product_id:
            Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
    order.stock_released = True


def _uncount_sales(order: Order) -> None:
    for item in order.items.all():
        if item.product_id:
            Product.objects.filter(pk=item.product_id, sold_count__gte=item.quantity).update(
                sold_count=F("sold_count") - item.quantity
            )


def _lock(order: Order) -> Order:
    return Order.objects.select_for_update().select_related("shop", "shop__owner", "buyer", "payment").get(pk=order.pk)


def _order_for_payment(payment: Payment) -> Order | None:
    if payment.content_type_id != ContentType.objects.get_for_model(Order).pk:
        return None
    return Order.objects.select_for_update().select_related("shop", "shop__owner", "buyer").filter(pk=payment.object_id).first()


def release_expired_orders() -> int:
    """Commandes non payées après 30 minutes : annulées, stock rendu."""
    count = 0
    expired = Order.objects.filter(status=Order.Status.PENDING, created_at__lt=timezone.now() - UNPAID_HOLD)
    for order_id in expired.values_list("pk", flat=True):
        with transaction.atomic():
            order = Order.objects.select_for_update().select_related("payment").get(pk=order_id)
            if order.status != Order.Status.PENDING:
                continue
            order.status = Order.Status.CANCELLED
            order.cancelled_by = Order.CancelledBy.SYSTEM
            order.cancel_reason = "Commande non payée dans les 30 minutes."
            order.cancelled_at = timezone.now()
            _release_stock(order)
            order.save(update_fields=["status", "cancelled_by", "cancel_reason", "cancelled_at", "stock_released"])
            if order.payment and order.payment.is_pending:
                complete_payment(order.payment, "cancel")
            count += 1
    return count


# --- Suites du paiement (registre des paiements) -------------------------------------------------


def on_payment_success(payment: Payment) -> None:
    order = _order_for_payment(payment)
    if order is None:
        return
    if order.status != Order.Status.PENDING:
        # Commande annulée ou expirée entre-temps : l'acheteur est remboursé.
        refund_payment(payment, "Commande annulée avant le paiement : remboursement automatique.")
        return
    order.status = Order.Status.PAID
    order.paid_at = payment.paid_at or timezone.now()
    order.payment = payment
    order.save(update_fields=["status", "paid_at", "payment"])
    for item in order.items.all():
        if item.product_id:
            Product.objects.filter(pk=item.product_id).update(sold_count=F("sold_count") + item.quantity)
    notify(
        order.shop.owner,
        Notification.Kind.ORDER_RECEIVED,
        f"Nouvelle commande {order.reference} : {order.total} XAF",
        f"@{order.buyer.username} · {order.item_count} article(s) à expédier à {order.city}.",
        url=reverse("marketplace:orders_received"),
    )


def on_payment_cancel(payment: Payment) -> None:
    order = _order_for_payment(payment)
    if order is None or order.status != Order.Status.PENDING or order.payment_id != payment.pk:
        return
    order.status = Order.Status.CANCELLED
    order.cancelled_by = Order.CancelledBy.BUYER
    order.cancel_reason = "Paiement annulé."
    order.cancelled_at = timezone.now()
    _release_stock(order)
    order.save(update_fields=["status", "cancelled_by", "cancel_reason", "cancelled_at", "stock_released"])


def on_payment_refund(payment: Payment) -> None:
    """Remboursement décidé ailleurs (équipe MITRUN) : la commande est marquée remboursée."""
    order = _order_for_payment(payment)
    if order is None or order.status in (Order.Status.REFUNDED, Order.Status.CANCELLED):
        return
    was_shipped = order.status in (Order.Status.SHIPPED, Order.Status.DELIVERED)
    if order.status != Order.Status.PENDING:
        _uncount_sales(order)
    order.status = Order.Status.REFUNDED
    order.cancelled_by = order.cancelled_by or Order.CancelledBy.SYSTEM
    order.cancelled_at = timezone.now()
    if not was_shipped:
        _release_stock(order)
    order.save(update_fields=["status", "cancelled_by", "cancelled_at", "stock_released"])
    notify(
        order.shop.owner,
        Notification.Kind.ORDER_CANCELLED,
        f"Commande {order.reference} remboursée",
        "L'équipe MITRUN a remboursé l'acheteur.",
        url=reverse("marketplace:orders_received"),
    )


# --- Suivi : annulations, expédition, livraison ------------------------------------------------------


def _close_as_refunded(order: Order, by: str, reason: str) -> None:
    order.status = Order.Status.REFUNDED
    order.cancelled_by = by
    order.cancel_reason = reason[:255]
    order.cancelled_at = timezone.now()
    _release_stock(order)
    _uncount_sales(order)
    order.save(update_fields=["status", "cancelled_by", "cancel_reason", "cancelled_at", "stock_released"])


@transaction.atomic
def buyer_cancel(order: Order, buyer, reason: str = "") -> Order:
    order = _lock(order)
    if order.buyer_id != buyer.pk:
        raise ShopError("Cette commande n'est pas la tienne.")
    if order.status in (Order.Status.SHIPPED, Order.Status.DELIVERED):
        raise ShopError("Cette commande est déjà expédiée : elle ne peut plus être annulée ni retournée.")
    if not order.buyer_can_cancel:
        raise ShopError("Cette commande est déjà close.")
    reason = reason.strip() or "Annulée par l'acheteur."
    if order.status == Order.Status.PENDING:
        order.status = Order.Status.CANCELLED
        order.cancelled_by = Order.CancelledBy.BUYER
        order.cancel_reason = reason[:255]
        order.cancelled_at = timezone.now()
        _release_stock(order)
        order.save(update_fields=["status", "cancelled_by", "cancel_reason", "cancelled_at", "stock_released"])
        if order.payment and order.payment.is_pending:
            complete_payment(order.payment, "cancel")
        return order
    _close_as_refunded(order, Order.CancelledBy.BUYER, reason)
    refund_payment(order.payment, f"Commande {order.reference} annulée par l'acheteur", actor=buyer)
    notify(
        order.shop.owner,
        Notification.Kind.ORDER_CANCELLED,
        f"Commande {order.reference} annulée par l'acheteur",
        f"@{order.buyer.username} a annulé avant l'expédition : il est remboursé, le stock est rendu.",
        url=reverse("marketplace:orders_received"),
    )
    return order


@transaction.atomic
def seller_cancel(order: Order, seller, reason: str) -> Order:
    order = _lock(order)
    if order.shop.owner_id != seller.pk:
        raise ShopError("Cette commande ne concerne pas ta boutique.")
    if order.status in (Order.Status.SHIPPED, Order.Status.DELIVERED):
        raise ShopError("Cette commande est déjà expédiée : elle ne peut plus être annulée.")
    if order.status != Order.Status.PAID:
        raise ShopError("Seule une commande payée et pas encore expédiée peut être annulée.")
    reason = reason.strip()
    if not reason:
        raise ShopError("Indique le motif de l'annulation à l'acheteur.")
    _close_as_refunded(order, Order.CancelledBy.SELLER, reason)
    refund_payment(order.payment, f"Commande {order.reference} annulée par la boutique : {reason}", actor=seller)
    notify(
        order.buyer,
        Notification.Kind.ORDER_CANCELLED,
        f"Commande {order.reference} annulée par {order.shop.name}",
        f"Motif : {reason}. Tu es remboursé intégralement.",
        url=order.get_absolute_url(),
    )
    return order


@transaction.atomic
def ship(order: Order, seller, tracking_note: str = "") -> Order:
    order = _lock(order)
    if order.shop.owner_id != seller.pk:
        raise ShopError("Cette commande ne concerne pas ta boutique.")
    if order.status != Order.Status.PAID:
        raise ShopError("Seule une commande payée peut être expédiée.")
    order.status = Order.Status.SHIPPED
    order.shipped_at = timezone.now()
    order.tracking_note = tracking_note.strip()[:255]
    order.save(update_fields=["status", "shipped_at", "tracking_note"])
    notify(
        order.buyer,
        Notification.Kind.ORDER_SHIPPED,
        f"Commande {order.reference} expédiée",
        order.tracking_note or f"{order.shop.name} a expédié ta commande.",
        url=order.get_absolute_url(),
    )
    return order


@transaction.atomic
def mark_delivered(order: Order, user) -> Order:
    """L'acheteur confirme la réception, ou le vendeur indique la livraison."""
    order = _lock(order)
    is_buyer, is_seller = order.buyer_id == user.pk, order.shop.owner_id == user.pk
    if not (is_buyer or is_seller):
        raise ShopError("Cette commande ne te concerne pas.")
    if order.status != Order.Status.SHIPPED:
        raise ShopError("Seule une commande expédiée peut être marquée comme livrée.")
    order.status = Order.Status.DELIVERED
    order.delivered_at = timezone.now()
    order.save(update_fields=["status", "delivered_at"])
    if is_buyer:
        notify(
            order.shop.owner,
            Notification.Kind.ORDER_DELIVERED,
            f"Commande {order.reference} reçue",
            f"@{order.buyer.username} a confirmé la réception.",
            url=reverse("marketplace:orders_received"),
        )
    else:
        notify(
            order.buyer,
            Notification.Kind.ORDER_DELIVERED,
            f"Commande {order.reference} livrée",
            f"{order.shop.name} indique que ta commande est livrée. Pense à noter les produits.",
            url=order.get_absolute_url(),
        )
    return order


@transaction.atomic
def toggle_product(product: Product, owner) -> Product:
    product = Product.objects.select_for_update().select_related("shop").get(pk=product.pk)
    if product.shop.owner_id != owner.pk:
        raise ShopError("Ce produit n'est pas le tien.")
    product.is_visible = not product.is_visible
    product.save(update_fields=["is_visible", "updated_at"])
    return product
