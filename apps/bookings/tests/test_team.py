"""
Cotisation d'équipe : un capitaine réserve, chaque joueur paie sa part (paiement
MITRUN ordinaire), la réservation est réglée quand la somme est réunie ; sinon tout
le monde est remboursé à la date limite et le créneau est libéré.
"""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.bookings import services, team
from apps.bookings.models import Booking, TeamCollection
from apps.finance.models import LedgerEntry, Receipt
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment
from apps.professional_profiles.models import FacilityManagerProfile

from .test_bookings import PASSWORD, make_facility

User = get_user_model()


def settle(payment, outcome="success"):
    choose_method(payment, "mtn", "657318872")
    complete_payment(payment, outcome)
    payment.refresh_from_db()
    return payment


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class TeamCollectionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Arena SARL")
        self.captain = User.objects.create_user("capitaine", "capitaine@example.com", PASSWORD)
        self.players = [User.objects.create_user(f"joueur{i}", f"joueur{i}@example.com", PASSWORD) for i in range(4)]
        # 10 000 XAF de l'heure, 1 h : 10 000 XAF pour 3 joueurs -> parts de 3 334 XAF.
        self.facility = make_facility(self.manager, hourly_price=10000)
        self.day = timezone.localdate() + timedelta(days=3)

    def launch(self, participants=3, hours=24, start=10, captain=None):
        booking = services.create_booking(
            self.facility, captain or self.captain, self.day, start, 1, team=(participants, hours)
        )
        return booking.collection

    def pay_share(self, collection, user, **kwargs):
        return settle(team.contribute(collection, user, **kwargs))

    # --- Lancement ---------------------------------------------------------------------------

    def test_launch_from_the_booking_form(self):
        self.client.force_login(self.captain)
        response = self.client.post(reverse("bookings:book", args=[self.facility.pk]), {
            "date": self.day.isoformat(), "start_hour": 10, "hours": 1,
            "payer": "equipe", "participants": 4, "deadline_hours": 12,
        })
        collection = TeamCollection.objects.get()
        self.assertRedirects(response, collection.get_absolute_url())
        booking = collection.booking
        self.assertEqual((booking.status, booking.payment, booking.paid_at), (Booking.Status.PENDING, None, None))
        self.assertEqual((collection.participants, collection.share, collection.captain), (4, 2500, self.captain))
        self.assertAlmostEqual((collection.deadline - timezone.now()).total_seconds(), 12 * 3600, delta=60)
        self.assertGreaterEqual(len(collection.token), 30)

    def test_team_requires_a_number_of_participants(self):
        self.client.force_login(self.captain)
        response = self.client.post(reverse("bookings:book", args=[self.facility.pk]), {
            "date": self.day.isoformat(), "start_hour": 10, "hours": 1, "payer": "equipe",
        })
        self.assertRedirects(response, self.facility.get_absolute_url() + "#reserver", fetch_redirect_response=False)
        self.assertFalse(Booking.objects.exists())

    def test_solo_booking_is_unchanged(self):
        self.client.force_login(self.captain)
        self.client.post(reverse("bookings:book", args=[self.facility.pk]), {
            "date": self.day.isoformat(), "start_hour": 10, "hours": 1, "payer": "solo",
        })
        booking = Booking.objects.get()
        self.assertIsNotNone(booking.payment)
        self.assertFalse(TeamCollection.objects.exists())

    def test_deadline_ends_one_hour_before_the_slot_and_close_slots_are_refused(self):
        start_at = timezone.now() + timedelta(hours=5)
        self.assertEqual(team.deadline_for(start_at, 48), start_at - timedelta(hours=1))
        with self.assertRaises(team.TeamError):
            team.deadline_for(timezone.now() + timedelta(hours=2), 2)

    def test_a_captain_cannot_hold_more_than_two_open_collections(self):
        self.launch(start=10)
        self.launch(start=12)
        with self.assertRaises(services.BookingError):
            self.launch(start=14)
        self.assertEqual(Booking.objects.count(), 2)  # la 3e réservation est annulée avec la transaction

    def test_slot_stays_blocked_until_the_deadline(self):
        collection = self.launch()
        Booking.objects.filter(pk=collection.booking_id).update(created_at=timezone.now() - timedelta(hours=2))
        services.release_expired_holds()
        collection.booking.refresh_from_db()
        self.assertEqual(collection.booking.status, Booking.Status.PENDING)  # pas la règle des 30 minutes
        with self.assertRaises(services.BookingError):
            services.create_booking(self.facility, self.players[0], self.day, 10, 1)

    # --- Parts --------------------------------------------------------------------------------

    def test_full_collection_settles_the_booking(self):
        collection = self.launch()
        shares = [self.pay_share(collection, user) for user in (self.captain, self.players[0], self.players[1])]
        # Arrondi au franc supérieur, la dernière part s'ajuste : jamais plus que le total.
        self.assertEqual([p.amount for p in shares], [Decimal(3334), Decimal(3334), Decimal(3332)])
        self.assertTrue(all(p.status == Payment.Status.SUCCEEDED for p in shares))
        collection.refresh_from_db()
        booking = collection.booking
        booking.refresh_from_db()
        self.assertEqual(collection.status, TeamCollection.Status.COMPLETED)
        self.assertIsNotNone(booking.paid_at)
        self.assertEqual(booking.status, Booking.Status.PENDING)  # le gestionnaire confirme toujours
        # Chaque part : écriture au grand livre et reçu.
        self.assertEqual(LedgerEntry.objects.filter(payment__in=shares).count(), 3)
        self.assertEqual(Receipt.objects.filter(payment__in=shares).count(), 3)
        self.assertTrue(Notification.objects.filter(recipient=self.manager, title__startswith="Nouvelle réservation à confirmer").exists())
        self.assertEqual(Notification.objects.filter(kind=Notification.Kind.TEAM_COMPLETED).count(), 3)
        self.assertEqual(Notification.objects.filter(recipient=self.captain, kind=Notification.Kind.TEAM_CONTRIBUTION).count(), 2)
        # Le gestionnaire peut maintenant confirmer la réservation, comme une réservation payée.
        services.confirm_booking(booking, self.manager)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)

    def test_one_share_per_player_and_pending_share_is_resumed(self):
        collection = self.launch()
        first = team.contribute(collection, self.players[0])
        self.assertEqual(team.contribute(collection, self.players[0]), first)  # même paiement repris
        settle(first)
        with self.assertRaises(team.TeamError):
            team.contribute(collection, self.players[0])

    def test_pending_shares_never_exceed_the_total(self):
        collection = self.launch(participants=2)
        team.contribute(collection, self.players[0])
        team.contribute(collection, self.players[1])
        with self.assertRaises(team.TeamError):
            team.contribute(collection, self.players[2])
        figures = team.state(collection)
        self.assertEqual((figures["held"], figures["available"]), (Decimal(10000), Decimal(0)))

    def test_captain_can_cover_the_rest_but_not_the_others(self):
        collection = self.launch(participants=5)
        self.pay_share(collection, self.players[0])
        with self.assertRaises(team.TeamError):
            team.contribute(collection, self.players[1], cover_rest=True)
        rest = self.pay_share(collection, self.captain, cover_rest=True)
        self.assertEqual(rest.amount, Decimal(8000))
        collection.refresh_from_db()
        self.assertEqual(collection.status, TeamCollection.Status.COMPLETED)

    def test_overpayment_is_refunded_automatically(self):
        collection = self.launch(participants=2)
        stale = team.contribute(collection, self.players[0])
        # La réservation de 15 min expire, deux autres joueurs complètent la somme…
        Payment.objects.filter(pk=stale.pk).update(created_at=timezone.now() - timedelta(minutes=20))
        self.pay_share(collection, self.players[1])
        self.pay_share(collection, self.players[2])
        # … puis le paiement en retard aboutit quand même : il est remboursé, jamais de trop-perçu.
        settle(stale)
        self.assertEqual(stale.status, Payment.Status.REFUNDED)
        self.assertEqual(team.state(collection)["collected"], Decimal(10000))

    def test_manager_cannot_contribute(self):
        collection = self.launch()
        with self.assertRaises(team.TeamError):
            team.contribute(collection, self.manager)

    # --- Clôture -------------------------------------------------------------------------------

    def test_expired_collection_refunds_everyone_and_frees_the_slot(self):
        collection = self.launch()
        paid = self.pay_share(collection, self.players[0])
        pending = team.contribute(collection, self.players[1])
        TeamCollection.objects.filter(pk=collection.pk).update(deadline=timezone.now() - timedelta(minutes=1))
        services.release_expired_holds()
        collection.refresh_from_db()
        paid.refresh_from_db()
        pending.refresh_from_db()
        self.assertEqual(collection.status, TeamCollection.Status.EXPIRED)
        self.assertEqual(paid.status, Payment.Status.REFUNDED)
        self.assertNotEqual(pending.status, Payment.Status.PENDING)
        booking = Booking.objects.get(pk=collection.booking_id)
        self.assertEqual((booking.status, booking.cancelled_by), (Booking.Status.CANCELLED, Booking.CancelledBy.SYSTEM))
        self.assertTrue(Notification.objects.filter(recipient=self.captain, kind=Notification.Kind.TEAM_CLOSED).exists())
        # Le créneau est de nouveau libre.
        services.create_booking(self.facility, self.players[2], self.day, 10, 1)
        with self.assertRaises(team.TeamError):
            team.contribute(collection, self.players[3])

    def test_only_the_captain_cancels(self):
        collection = self.launch()
        paid = self.pay_share(collection, self.players[0])
        with self.assertRaises(team.TeamError):
            team.cancel(collection, self.players[0])
        self.assertEqual(team.cancel(collection, self.captain), 1)
        paid.refresh_from_db()
        collection.refresh_from_db()
        self.assertEqual((collection.status, paid.status), (TeamCollection.Status.CANCELLED, Payment.Status.REFUNDED))
        self.assertEqual(Booking.objects.get(pk=collection.booking_id).status, Booking.Status.CANCELLED)

    def test_manager_refusal_refunds_every_contributor(self):
        collection = self.launch(participants=2)
        shares = [self.pay_share(collection, user) for user in (self.players[0], self.players[1])]
        services.refuse_booking(collection.booking, self.manager, "Terrain en travaux.")
        for payment in shares:
            payment.refresh_from_db()
            self.assertEqual(payment.status, Payment.Status.REFUNDED)

    # --- Pages ---------------------------------------------------------------------------------

    def test_collection_page_by_secret_link(self):
        collection = self.launch()
        self.pay_share(collection, self.players[0])
        self.assertEqual(self.client.get(reverse("bookings:collection", args=["inconnu"])).status_code, 404)
        # Visiteur : montants visibles, noms cachés.
        response = self.client.get(collection.get_absolute_url())
        self.assertContains(response, "Payer ma part")
        self.assertNotContains(response, "@joueur0")
        # Capitaine : lien d'invitation, QR code et annulation.
        self.client.force_login(self.captain)
        response = self.client.get(collection.get_absolute_url())
        self.assertContains(response, "Invite ton équipe")
        self.assertContains(response, "<svg")
        self.assertContains(response, "@joueur0")
        self.assertContains(response, reverse("bookings:collection_cancel", args=[collection.token]))

    def test_pay_view_redirects_to_checkout_and_requires_login(self):
        collection = self.launch()
        url = reverse("bookings:collection_pay", args=[collection.token])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("/paiements/", response["Location"])
        self.assertFalse(collection.contributions().exists())
        self.client.force_login(self.players[0])
        response = self.client.post(url)
        payment = collection.contributions().get()
        self.assertEqual(payment.purpose, Payment.Purpose.TEAM)
        self.assertIn(payment.reference, response["Location"])

    def test_cancel_view_by_a_player_is_refused(self):
        collection = self.launch()
        self.client.force_login(self.players[0])
        self.client.post(reverse("bookings:collection_cancel", args=[collection.token]))
        collection.refresh_from_db()
        self.assertEqual(collection.status, TeamCollection.Status.OPEN)

    def test_my_bookings_lists_joined_collections(self):
        collection = self.launch()
        self.pay_share(collection, self.players[0])
        self.client.force_login(self.players[0])
        response = self.client.get(reverse("bookings:mine"))
        self.assertContains(response, "Cotisations auxquelles tu participes")
        self.assertContains(response, collection.get_absolute_url())
