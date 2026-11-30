"""
Commande planifiable (cron, planificateur de tâches Windows) :

    python manage.py mitrun_rappels

1. Entretien : libère les créneaux, commandes et inscriptions non payés après
   30 minutes, termine les réservations et événements passés, expire les abonnements ;
2. Rappels : envoie, une seule fois chacun, les rappels dus à tous les membres.

Conseillé : toutes les 10 minutes. Sans effet si rien n'est dû.
"""

from django.core.management.base import BaseCommand

from apps.core.reminders import send_due_reminders


def housekeeping() -> dict:
    results = {}
    from apps.bookings.services import complete_past_bookings, release_expired_holds as release_bookings
    from apps.events.services import finish_past_events, release_expired_holds as release_registrations
    from apps.marketplace.services import release_expired_orders
    from apps.offers.services import expire_subscriptions

    results["réservations non payées libérées"] = release_bookings()
    results["réservations terminées"] = complete_past_bookings()
    results["commandes non payées annulées"] = release_expired_orders()
    results["inscriptions non payées libérées"] = release_registrations()
    results["événements terminés"] = finish_past_events()
    results["abonnements expirés"] = expire_subscriptions()
    return results


class Command(BaseCommand):
    help = "Envoie les rappels dus (veille de réservation ou d'événement, fins d'abonnement, de Booster et de badge) et fait l'entretien."

    def add_arguments(self, parser):
        parser.add_argument("--sans-entretien", action="store_true", help="N'envoie que les rappels.")

    def handle(self, *args, **options):
        if not options["sans_entretien"]:
            for label, count in housekeeping().items():
                self.stdout.write(f"Entretien · {label} : {count}")
        total = 0
        for label, count in send_due_reminders().items():
            total += count
            self.stdout.write(f"Rappels · {label} : {count}")
        self.stdout.write(self.style.SUCCESS(f"{total} rappel(s) envoyé(s)."))
