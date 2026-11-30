from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Review(models.Model):
    """Avis et note (1 à 5) laissés par un membre sur un coach ou un espace."""

    class Target(models.TextChoices):
        COACH = "coach", "Coach"
        FACILITY = "facility", "Espace sportif"
        PRODUCT = "product", "Produit"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="auteur", on_delete=models.CASCADE, related_name="reviews_written"
    )
    pro = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="pro concerné", on_delete=models.CASCADE, related_name="reviews_received"
    )
    target_type = models.CharField("objet", max_length=10, choices=Target.choices)
    target_id = models.PositiveBigIntegerField("identifiant de l'objet")
    rating = models.PositiveSmallIntegerField("note", validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField("commentaire", max_length=1000, blank=True)
    is_verified_client = models.BooleanField("client vérifié", default=False)
    is_hidden = models.BooleanField("masqué par la modération", default=False)
    created_at = models.DateTimeField("publié le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "avis"
        verbose_name_plural = "avis"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["author", "target_type", "target_id"], name="one_review_per_target"),
        ]
        indexes = [models.Index(fields=["target_type", "target_id"])]

    def __str__(self) -> str:
        return f"{self.rating}/5 · {self.author} → {self.get_target_type_display()} #{self.target_id}"
