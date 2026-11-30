from django.db import migrations


def create_missing_profiles(apps, schema_editor):
    """Crée un profil pour les membres inscrits avant l'application des profils."""
    User = apps.get_model("accounts", "User")
    Profile = apps.get_model("profiles", "Profile")
    existing = set(Profile.objects.values_list("user_id", flat=True))
    Profile.objects.bulk_create(
        [Profile(user_id=user_id, country="Cameroun") for user_id in User.objects.values_list("id", flat=True) if user_id not in existing]
    )


class Migration(migrations.Migration):
    dependencies = [
        ("profiles", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_missing_profiles, migrations.RunPython.noop),
    ]
