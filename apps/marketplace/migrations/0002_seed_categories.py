from django.db import migrations
from django.utils.text import slugify

from apps.marketplace.categories import CATEGORIES, OTHER


def seed(apps, schema_editor):
    Category = apps.get_model("marketplace", "Category")
    for position, name in enumerate(CATEGORIES, start=1):
        Category.objects.update_or_create(
            slug=slugify(name)[:90],
            defaults={"name": name, "position": position, "is_other": name == OTHER},
        )


def unseed(apps, schema_editor):
    Category = apps.get_model("marketplace", "Category")
    Category.objects.filter(slug__in=[slugify(name)[:90] for name in CATEGORIES], products__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("marketplace", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
