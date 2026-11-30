from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Sum
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.audit import audit
from apps.core.http import is_ajax, json_error
from apps.core.models import AuditLog
from apps.core.ratelimit import rate_limit
from apps.core.security import next_url_from_request
from apps.finance.options import is_verified
from apps.payments.services import checkout_url
from apps.professional_profiles.decorators import pro_required
from apps.professional_profiles.models import SellerProfile
from apps.reviews import services as reviews
from apps.reviews.models import Review

from . import services
from .forms import ORDER_FILTERS, CancelForm, CheckoutForm, ProductForm, ShipForm, ShopForm
from .models import CartItem, Category, Order, Product, Shop
from .services import ShopError, visible_products

SELLER = "seller"
SORTS = {
    "": ("-is_boosted", "-created_at"),
    "prix": ("price", "-created_at"),
    "prix-desc": ("-price", "-created_at"),
    "populaires": ("-sold_count", "-created_at"),
}


def _quantity(raw, default: int = 1) -> int:
    try:
        return max(0, min(int(raw), services.MAX_QUANTITY))
    except (TypeError, ValueError):
        return default


# --- Catalogue public --------------------------------------------------------------------------


def product_list(request):
    products = visible_products()
    query = (request.GET.get("q") or "").strip()[:100]
    category = Category.objects.filter(slug=request.GET.get("categorie") or "").first()
    sort = request.GET.get("tri") or ""
    if sort not in SORTS:
        sort = ""
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(description__icontains=query) | Q(category_other__icontains=query) | Q(shop__name__icontains=query)
        )
    if category:
        products = products.filter(category=category)
    page = Paginator(products.order_by(*SORTS[sort]), 24).get_page(request.GET.get("page"))
    categories = Category.objects.annotate(
        n=Count("products", filter=Q(products__in=visible_products().values("pk")))
    ).order_by("position")
    return render(
        request,
        "marketplace/product_list.html",
        {
            "page": page,
            "query": query,
            "category": category,
            "categories": categories,
            "popular_categories": sorted((c for c in categories if c.n), key=lambda c: -c.n)[:8],
            "sort": sort,
            "sorts": (("", "Pertinence"), ("prix", "Prix croissant"), ("prix-desc", "Prix décroissant"), ("populaires", "Les plus vendus")),
            "filtered": bool(query or category),
        },
    )


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("shop", "shop__owner", "shop__owner__profile", "category").prefetch_related("images"),
        pk=pk,
    )
    is_owner = request.user.is_authenticated and request.user.pk == product.shop.owner_id
    purchasable = services.is_purchasable(product)
    if not purchasable and not (is_owner or request.user.is_staff):
        raise Http404
    own_review = None
    if request.user.is_authenticated:
        own_review = Review.objects.filter(author=request.user, target_type=Review.Target.PRODUCT, target_id=product.pk).first()
    gallery = [product.photo.url] + [image.image.url for image in product.images.all()]
    return render(
        request,
        "marketplace/product_detail.html",
        {
            "product": product,
            "shop": product.shop,
            "is_owner": is_owner,
            "purchasable": purchasable,
            "gallery": gallery,
            "max_quantity": min(product.stock, services.MAX_QUANTITY),
            "seller_verified": is_verified(product.shop.owner),
            "shop_product_count": visible_products().filter(shop=product.shop).count(),
            "similar": visible_products().filter(category=product.category).exclude(pk=product.pk).order_by("-is_boosted", "-created_at")[:4],
            "review_summary": reviews.summary(Review.Target.PRODUCT, product.pk),
            "reviews": reviews.recent(Review.Target.PRODUCT, product.pk),
            "own_review": own_review,
            "review_target": Review.Target.PRODUCT,
            "review_target_id": product.pk,
            "can_review": request.user.is_authenticated and not is_owner,
        },
    )


def shop_detail(request, slug):
    shop = get_object_or_404(Shop.objects.select_related("owner", "owner__profile"), slug=slug)
    is_owner = request.user.is_authenticated and request.user.pk == shop.owner_id
    if not services.shop_is_public(shop) and not (is_owner or request.user.is_staff):
        raise Http404
    products = visible_products().filter(shop=shop).order_by("-created_at")
    page = Paginator(products, 24).get_page(request.GET.get("page"))
    rating = Review.objects.filter(pro=shop.owner, target_type=Review.Target.PRODUCT, is_hidden=False).aggregate(
        average=Avg("rating"), count=Count("id")
    )
    return render(
        request,
        "marketplace/shop_detail.html",
        {
            "shop": shop,
            "is_owner": is_owner,
            "is_open": services.shop_is_public(shop),
            "page": page,
            "seller_verified": is_verified(shop.owner),
            "sold": products.aggregate(n=Sum("sold_count"))["n"] or 0,
            "rating_average": f"{rating['average']:.1f}".replace(".", ",") if rating["average"] else None,
            "rating_count": rating["count"],
        },
    )


# --- Panier -----------------------------------------------------------------------------------


def _cart_context(user) -> dict:
    groups = services.group_by_shop(list(services.cart_lines(user)))
    return {
        "groups": groups,
        "cart_total": sum(group["subtotal"] for group in groups),
        "cart_items_count": sum(group["count"] for group in groups),
    }


@member_required
@require_POST
@rate_limit("cart", by="user")
def cart_add(request, pk):
    product = get_object_or_404(Product.objects.select_related("shop"), pk=pk)
    quantity = _quantity(request.POST.get("quantity"), 1) or 1
    try:
        item = services.add_to_cart(request.user, product, quantity)
    except ShopError as error:
        if is_ajax(request):
            return json_error(str(error))
        messages.error(request, str(error))
        return redirect(next_url_from_request(request, fallback=product.get_absolute_url()))
    message = f"« {product.name} » ajouté au panier ({item.quantity})."
    count = services.cart_count(request.user)
    if is_ajax(request):
        return JsonResponse({"ok": True, "message": message, "count": count, "preview_url": reverse("marketplace:cart_preview")})
    messages.success(request, message)
    return redirect(next_url_from_request(request, fallback=reverse("marketplace:cart")))


@member_required
@require_GET
def cart(request):
    return render(request, "marketplace/cart.html", _cart_context(request.user))


@member_required
@require_GET
def cart_preview(request):
    """Contenu de l'aperçu latéral du panier (fragment HTML)."""
    return render(request, "marketplace/_cart_drawer.html", _cart_context(request.user))


@member_required
@require_POST
@rate_limit("cart", by="user")
def cart_update(request, pk):
    item = get_object_or_404(CartItem.objects.select_related("product"), pk=pk, user=request.user)
    services.set_quantity(item, _quantity(request.POST.get("quantity"), item.quantity))
    if is_ajax(request):
        return JsonResponse({"ok": True, "count": services.cart_count(request.user)})
    return redirect("marketplace:cart")


@member_required
@require_POST
def cart_remove(request, pk):
    item = get_object_or_404(CartItem.objects.select_related("product"), pk=pk, user=request.user)
    name = item.product.name
    item.delete()
    if is_ajax(request):
        return JsonResponse({"ok": True, "count": services.cart_count(request.user), "message": f"« {name} » retiré du panier."})
    messages.info(request, f"« {name} » retiré du panier.")
    return redirect("marketplace:cart")


# --- Commande ------------------------------------------------------------------------------------


def _checkout_lines(request):
    """
    Deux entrées : « Commander » une boutique du panier (?boutique=ID) ou
    « Acheter maintenant » un produit (?produit=ID&quantite=N).
    Renvoie (boutique, [(produit, quantité)], depuis_le_panier).
    """
    source = request.POST if request.method == "POST" else request.GET
    if source.get("produit"):
        product = get_object_or_404(Product.objects.select_related("shop", "category"), pk=_quantity(source.get("produit"), 0))
        return product.shop, [(product, _quantity(source.get("quantite"), 1) or 1)], False
    shop = get_object_or_404(Shop, pk=_quantity(source.get("boutique"), 0))
    groups = services.group_by_shop(list(services.cart_lines(request.user).filter(product__shop=shop)))
    lines = [(line.product, min(line.quantity, line.product.stock)) for group in groups for line in group["lines"] if not line.unavailable]
    return shop, lines, True


@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("orders", by="user")
def checkout(request):
    services.release_expired_orders()
    shop, lines, from_cart = _checkout_lines(request)
    if not lines:
        messages.info(request, "Rien à commander dans cette boutique : ton panier est vide ou les articles ne sont plus disponibles.")
        return redirect("marketplace:cart")
    profile = getattr(request.user, "profile", None)
    form = CheckoutForm(
        request.POST or None,
        initial={"phone": request.user.phone, "city": getattr(profile, "city", "")},
    )
    if request.method == "POST" and form.is_valid():
        try:
            order = services.place_order(buyer=request.user, shop=shop, lines=lines, from_cart=from_cart, **form.cleaned_data)
        except ShopError as error:
            messages.error(request, str(error))
        else:
            audit(AuditLog.Action.CREATE, request=request, target=order, message=f"Commande {order.reference} · {order.total} XAF")
            return redirect(checkout_url(order.payment))
    summary = [{"product": product, "quantity": quantity, "total": product.price * quantity} for product, quantity in lines]
    return render(
        request,
        "marketplace/checkout.html",
        {
            "form": form,
            "shop": shop,
            "summary": summary,
            "total": sum(row["total"] for row in summary),
            "from_cart": from_cart,
            "source_product": lines[0][0] if not from_cart else None,
            "source_quantity": lines[0][1] if not from_cart else None,
        },
        status=400 if request.method == "POST" else 200,
    )


@member_required
def my_orders(request):
    services.release_expired_orders()
    orders = Order.objects.filter(buyer=request.user).select_related("shop", "payment", "payment__receipt").prefetch_related("items", "items__product")
    page = Paginator(orders, 10).get_page(request.GET.get("page"))
    return render(request, "marketplace/my_orders.html", {"page": page})


def _order_for(request, reference) -> Order:
    order = get_object_or_404(
        Order.objects.select_related("shop", "shop__owner", "buyer", "buyer__profile", "payment").prefetch_related("items", "items__product"),
        reference=reference,
    )
    if request.user.pk not in (order.buyer_id, order.shop.owner_id) and not request.user.is_staff:
        raise Http404
    return order


@member_required
def order_detail(request, reference):
    services.release_expired_orders()
    order = _order_for(request, reference)
    return render(
        request,
        "marketplace/order_detail.html",
        {
            "order": order,
            "is_buyer": request.user.pk == order.buyer_id,
            "is_seller": request.user.pk == order.shop.owner_id,
            "receipt": getattr(order.payment, "receipt", None) if order.payment else None,
            "cancel_form": CancelForm(),
            "ship_form": ShipForm(),
        },
    )


@member_required
@require_POST
def order_cancel(request, reference):
    order = _order_for(request, reference)
    form = CancelForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    try:
        order = services.buyer_cancel(order, request.user, reason)
    except ShopError as error:
        messages.error(request, str(error))
    else:
        audit(AuditLog.Action.UPDATE, request=request, target=order, message="Commande annulée par l'acheteur")
        messages.success(
            request,
            "Commande annulée. Tu es remboursé intégralement." if order.status == Order.Status.REFUNDED else "Commande annulée.",
        )
    return redirect(order.get_absolute_url())


@member_required
@require_POST
def order_confirm(request, reference):
    order = _order_for(request, reference)
    try:
        services.mark_delivered(order, request.user)
    except ShopError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Réception confirmée. Merci ! Tu peux maintenant noter les produits.")
    return redirect(order.get_absolute_url())


# --- Espace vendeur ------------------------------------------------------------------------------


def _own_shop(user) -> Shop | None:
    return Shop.objects.filter(owner=user).first()


@pro_required(SELLER)
@require_http_methods(["GET", "POST"])
def my_shop(request):
    shop = _own_shop(request.user)
    initial = {}
    if shop is None:
        seller = SellerProfile.objects.filter(user=request.user).first()
        initial = {
            "name": getattr(seller, "business_name", ""),
            "city": getattr(seller, "city", "") or getattr(getattr(request.user, "profile", None), "city", ""),
            "phone": request.user.phone,
            "description": getattr(seller, "description", ""),
        }
    form = ShopForm(request.POST or None, instance=shop, initial=initial)
    if request.method == "POST" and form.is_valid():
        created = shop is None
        shop = form.save(commit=False)
        shop.owner = request.user
        shop.save()
        audit(AuditLog.Action.CREATE if created else AuditLog.Action.UPDATE, request=request, target=shop, message="Boutique enregistrée")
        messages.success(request, "Boutique créée : ajoute maintenant tes produits." if created else "Boutique mise à jour.")
        return redirect("marketplace:my_products" if created else "marketplace:my_shop")
    stats = None
    if shop is not None:
        stats = {
            "products": shop.products.count(),
            "visible": shop.products.filter(is_visible=True).count(),
            "to_ship": shop.orders.filter(status=Order.Status.PAID).count(),
            "franchise_left": services.franchise_left(request.user),
            "revenue": shop.orders.filter(status__in=(Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED)).aggregate(
                n=Sum("total")
            )["n"] or 0,
        }
    return render(request, "marketplace/my_shop.html", {"form": form, "shop": shop, "stats": stats})


@pro_required(SELLER)
def my_products(request):
    shop = _own_shop(request.user)
    if shop is None:
        messages.info(request, "Crée d'abord ta boutique : nom, ville et téléphone suffisent.")
        return redirect("marketplace:my_shop")
    products = shop.products.select_related("category").annotate(extra=Count("images")).order_by("-created_at")
    return render(request, "marketplace/my_products.html", {"shop": shop, "products": products})


@pro_required(SELLER)
@require_http_methods(["GET", "POST"])
def product_create(request):
    shop = _own_shop(request.user)
    if shop is None:
        messages.info(request, "Crée d'abord ta boutique avant d'ajouter un produit.")
        return redirect("marketplace:my_shop")
    form = ProductForm(request.POST or None, request.FILES or None, instance=Product(shop=shop))
    if request.method == "POST" and form.is_valid():
        product = form.save()
        audit(AuditLog.Action.CREATE, request=request, target=product, message="Produit ajouté")
        messages.success(request, f"« {product.name} » est en ligne." if product.is_visible else f"« {product.name} » est enregistré (masqué).")
        return redirect("marketplace:my_products")
    return render(request, "marketplace/product_form.html", {"form": form, "product": None, "shop": shop})


@pro_required(SELLER)
@require_http_methods(["GET", "POST"])
def product_edit(request, pk):
    product = get_object_or_404(Product.objects.select_related("shop"), pk=pk, shop__owner=request.user)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        audit(AuditLog.Action.UPDATE, request=request, target=product, message="Produit modifié")
        messages.success(request, "Produit mis à jour.")
        return redirect("marketplace:my_products")
    return render(request, "marketplace/product_form.html", {"form": form, "product": product, "shop": product.shop})


@pro_required(SELLER)
@require_POST
def product_toggle(request, pk):
    product = get_object_or_404(Product, pk=pk, shop__owner=request.user)
    product = services.toggle_product(product, request.user)
    messages.success(request, "Produit visible dans la boutique." if product.is_visible else "Produit masqué.")
    return redirect("marketplace:my_products")


@pro_required(SELLER)
def orders_received(request):
    services.release_expired_orders()
    shop = _own_shop(request.user)
    if shop is None:
        messages.info(request, "Crée d'abord ta boutique pour recevoir des commandes.")
        return redirect("marketplace:my_shop")
    orders = shop.orders.exclude(status=Order.Status.PENDING).select_related("buyer", "buyer__profile", "payment").prefetch_related("items")
    status = request.GET.get("statut") or ""
    if status == "closed":
        orders = orders.filter(status__in=(Order.Status.CANCELLED, Order.Status.REFUNDED))
    elif status in (Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED):
        orders = orders.filter(status=status)
    else:
        status = ""
    page = Paginator(orders, 15).get_page(request.GET.get("page"))
    return render(
        request,
        "marketplace/orders_received.html",
        {
            "shop": shop,
            "page": page,
            "status": status,
            "filters": ORDER_FILTERS,
            "to_ship": shop.orders.filter(status=Order.Status.PAID).count(),
            "ship_form": ShipForm(),
            "cancel_form": CancelForm(),
        },
    )


@pro_required(SELLER)
@require_POST
def seller_order_action(request, reference, action):
    order = get_object_or_404(Order, reference=reference, shop__owner=request.user)
    try:
        if action == "expedier":
            form = ShipForm(request.POST)
            services.ship(order, request.user, form.cleaned_data["tracking_note"] if form.is_valid() else "")
            messages.success(request, f"Commande {order.reference} expédiée : l'acheteur est prévenu.")
        elif action == "livree":
            services.mark_delivered(order, request.user)
            messages.success(request, f"Commande {order.reference} marquée comme livrée.")
        elif action == "annuler":
            form = CancelForm(request.POST)
            services.seller_cancel(order, request.user, form.cleaned_data["reason"] if form.is_valid() else "")
            messages.success(request, f"Commande {order.reference} annulée : l'acheteur est remboursé, le stock est rendu.")
        else:
            raise Http404
    except ShopError as error:
        messages.error(request, str(error))
    else:
        audit(AuditLog.Action.UPDATE, request=request, target=order, message=f"Commande {order.reference} : {action}")
    return redirect(next_url_from_request(request, fallback=reverse("marketplace:orders_received")))
