"""
python manage.py mitrun_demo [--mot-de-passe MOTDEPASSE] [--force]

Charge les données de démonstration (comptes, pros validés, offres, boutique,
événements, paiements simulés, réseau social, communautés, modération).
Refusé hors du mode développement, sauf --force. Ne charge rien deux fois.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test import override_settings

from apps.core import demo


class Command(BaseCommand):
    help = "Charge les données de démonstration de MITRUN (base vide ou sans compte « equipe »)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--mot-de-passe", dest="password", default=demo.DEFAULT_PASSWORD,
            help="Mot de passe commun des comptes de démonstration.",
        )
        parser.add_argument(
            "--force", action="store_true",
            help="Autorise le chargement hors du mode développement (déconseillé en production).",
        )

    def handle(self, *args, password, force, **options):
        if not settings.DEBUG and not force:
            raise CommandError("Mode production : données de démonstration refusées (ajoute --force pour passer outre).")
        if len(password) < 10:
            raise CommandError("Choisis un mot de passe d'au moins 10 caractères.")
        try:
            # Les paiements de démonstration passent par la passerelle simulée.
            with override_settings(MITRUN_PAYMENT_SIMULATION=True), transaction.atomic():
                report = demo.load(password)
        except demo.DemoError as error:
            self.stdout.write(self.style.WARNING(str(error)))
            return
        for label, count in report.created.items():
            self.stdout.write(f"  {count:>3} {label}")
        self.stdout.write(self.style.SUCCESS(
            "Données de démonstration chargées. Comptes et mot de passe : voir MITRUN_V3_LISEZMOI.md."
        ))
