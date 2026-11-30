import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from apps.core.images import dated_upload_path
from apps.payments.models import Payment


def product_photo_upload_to(instance, filename):
    return dated_upload_path("produits")


class Category(models.Model):
    """Une des 46 catégories de la boutique (RG08). « Autre » exige une précision."""

    name = models.CharField("nom", max_length=80, unique=True)
    slug = models.SlugField("adresse", max_length=90, unique=True)
    position = models.PositiveSmallIntegerField("ordre", default=0)
    is_other = models.BooleanField("catégorie « Autre »", default=False)

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["position", "name"]

    def __str__(self) -> str:
        return self.name


class Shop(models.Model):
    """Une boutique par vendeur : nom, description, ville, téléphone, activation."""

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, verbose_name="vendeur", on_delete=models.CASCADE, related_name="shop")
    name = models.CharField("nom de la boutique", max_length=120)
    slug = models.SlugField("adresse", max_length=140, unique=True)
    description = models.TextField("description", max_length=2000, blank=True)
    city = models.CharField("ville", max_length=80)
    phone = models.CharField("téléphone", max_length=20)
    is_active = models.BooleanField("boutique ouverte", default=True, db_index=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "boutique"
        verbose_name_plural = "boutiques"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        super().save(*args, **kwargs)

    def _unique_slug(self) -> str:
        base = slugify(self.name)[:120] or "boutique"
        slug, n = base, 2
        while Shop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug, n = f"{base}-{n}", n + 1
        return slug

    def get_absolute_url(self) -> str:
        return reverse("marketplace:shop_detail", args=[self.slug])


class Product(models.Model):
    PHOTO_WIDTH = 1200
    MAX_EXTRA_PHOTOS = 8
    MIN_PRICE = 100

    class Condition(models.TextChoices):
        NEW = "new", "Neuf"
        LIKE_NEW = "like_new", "Comme neuf"
        GOOD = "good", "Bon état"
        FAIR = "fair", "État correct"
        REFURBISHED = "refurbished", "Reconditionné"

    shop = models.ForeignKey(Shop, verbose_name="boutique", on_delete=models.CASCADE, related_name="products")
    name = models.CharField("nom du produit", max_length=140)
    category = models.ForeignKey(Category, verbose_name="catégorie", on_delete=models.PROTECT, related_name="products")
    category_other = models.CharField("précision de la catégorie", max_length=80, blank=True)
    condition = models.CharField("état de l'article", max_length=12, choices=Condition.choices)
    description = models.TextField("description", max_length=4000)
    price = models.PositiveIntegerField("prix (XAF)", validators=[MinValueValidator(MIN_PRICE)])
    stock = models.PositiveIntegerField("stock", default=1, validators=[MaxValueValidator(100000)])
    photo = models.ImageField("photo principale", upload_to=product_photo_upload_to)
    is_visible = models.BooleanField("visible dans la boutique", default=True, db_index=True)
    sold_count = models.PositiveIntegerField("vendus", default=0)
    created_at = models.DateTimeField("ajouté le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "produit"
        verbose_name_plural = "produits"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["is_visible", "category"])]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("marketplace:product_detail", args=[self.pk])

    @property
    def in_stock(self) -> bool:
        return self.stock > 0

    @property
    def category_label(self) -> str:
        if self.category.is_other and self.category_other:
            return self.category_other
        return self.category.name


class ProductImage(models.Model):
    """Photos supplémentaires d'un produit (8 au maximum), carrées comme la principale."""

    product = models.ForeignKey(Product, verbose_name="produit", on_delete=models.CASCADE, related_name="images")
    image = models.ImageField("photo", upload_to=product_photo_upload_to)
    position = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "photo du produit"
        verbose_name_plural = "photos du produit"
        ordering = ["position", "pk"]

    def __str__(self) -> str:
        return f"Photo {self.position} · {self.product}"


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey(Product, verbose_name="produit", on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.PositiveSmallIntegerField("quantité", default=1, validators=[MinValueValidator(1), MaxValueValidator(99)])
    added_at = models.DateTimeField("ajouté le", auto_now_add=True)

    class Meta:
        verbose_name = "article du panier"
        verbose_name_plural = "articles des paniers"
        ordering = ["added_at"]
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="one_cart_line_per_product")]

    def __str__(self) -> str:
        return f"{self.user} · {self.quantity} × {self.product}"

    @property
    def line_total(self) -> int:
        return self.product.price * self.quantity


def new_order_reference() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "CMD-" + "".join(secrets.choice(alphabet) for _ in range(8))


class Order(models.Model):
    """
    Commande passée à une seule boutique (le panier est découpé par boutique).
    Le stock est réservé à la création et rendu si la commande est annulée ou
    n'est pas payée dans les 30 minutes. Pas de retour après expédition (RG09).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "En attente de paiement"
        PAID = "paid", "Payée · à préparer"
        SHIPPED = "shipped", "Expédiée"
        DELIVERED = "delivered", "Livrée"
        CANCELLED = "cancelled", "Annulée"
        REFUNDED = "refunded", "Annulée et remboursée"

    class CancelledBy(models.TextChoices):
        BUYER = "buyer", "Acheteur"
        SELLER = "seller", "Vendeur"
        SYSTEM = "system", "MITRUN"

    reference = models.CharField("référence", max_length=12, unique=True, default=new_order_reference, editable=False)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="acheteur", on_delete=models.PROTECT, related_name="orders")
    shop = models.ForeignKey(Shop, verbose_name="boutique", on_delete=models.PROTECT, related_name="orders")
    payment = models.OneToOneField(
        Payment, verbose_name="paiement", null=True, blank=True, on_delete=models.PROTECT, related_name="order"
    )
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    total = models.PositiveIntegerField("total (XAF)")
    address = models.CharField("adresse de livraison", max_length=255)
    city = models.CharField("ville", max_length=80)
    phone = models.CharField("téléphone", max_length=20)
    note = models.TextField("note au vendeur", max_length=500, blank=True)
    tracking_note = models.CharField("informations d'expédition", max_length=255, blank=True)
    cancel_reason = models.CharField("motif d'annulation", max_length=255, blank=True)
    cancelled_by = models.CharField("annulée par", max_length=10, choices=CancelledBy.choices, blank=True)
    stock_released = models.BooleanField("stock rendu", default=False)
    created_at = models.DateTimeField("passée le", auto_now_add=True)
    paid_at = models.DateTimeField("payée le", null=True, blank=True)
    shipped_at = models.DateTimeField("expédiée le", null=True, blank=True)
    delivered_at = models.DateTimeField("livrée le", null=True, blank=True)
    cancelled_at = models.DateTimeField("annulée le", null=True, blank=True)

    class Meta:
        verbose_name = "commande"
        verbose_name_plural = "commandes"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.reference} · {self.shop} · {self.get_status_display()}"

    def get_absolute_url(self) -> str:
        return reverse("marketplace:order_detail", args=[self.reference])

    @property
    def is_closed(self) -> bool:
        return self.status in (self.Status.CANCELLED, self.Status.REFUNDED, self.Status.DELIVERED)

    @property
    def buyer_can_cancel(self) -> bool:
        return self.status in (self.Status.PENDING, self.Status.PAID)

    @property
    def item_count(self) -> int:
        return sum(item.quantity for item in self.items.all())

    @property
    def steps(self) -> list[dict]:
        """Frise de suivi : payée, expédiée, livrée."""
        order = [self.Status.PAID, self.Status.SHIPPED, self.Status.DELIVERED]
        reached = {
            self.Status.PAID: self.paid_at,
            self.Status.SHIPPED: self.shipped_at,
            self.Status.DELIVERED: self.delivered_at,
        }
        labels = {self.Status.PAID: "Payée", self.Status.SHIPPED: "Expédiée", self.Status.DELIVERED: "Livrée"}
        return [{"label": labels[s], "at": reached[s], "done": reached[s] is not None} for s in order]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, verbose_name="commande", on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        Product, verbose_name="produit", null=True, blank=True, on_delete=models.SET_NULL, related_name="order_items"
    )
    name = models.CharField("produit (au moment de l'achat)", max_length=140)
    unit_price = models.PositiveIntegerField("prix unitaire (XAF)")
    quantity = models.PositiveSmallIntegerField("quantité", validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "ligne de commande"
        verbose_name_plural = "lignes de commande"
        ordering = ["pk"]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.name}"

    @property
    def line_total(self) -> int:
        return self.unit_price * self.quantity
