"""
Section « Événements » de l'accueil : 4 cartes au plus, choisies dans cet ordre —
mises en avant de l'équipe (pendant leur période), organisateurs Boostés, événements les plus proches.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import AuditLog
from apps.events.models import FeaturedEvent, SportEvent
from apps.events.services import home_events
from apps.finance.models import BoostSubscription
from apps.payments.services import create_payment

from .test_events import PASSWORD, make_event

User = get_user_model()


def boost(user, *, days_left=10):
    now = timezone.now()
    payment = create_payment(payer=user, purpose="booster", amount=2500, description="Booster")
    return BoostSubscription.objects.create(user=user, payment=payment, starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=days_left))


def feature(event, *, position=1, starts_in=timedelta(hours=-1), lasts=timedelta(days=7)):
    starts_at = timezone.now() + starts_in
    return FeaturedEvent.objects.create(event=event, position=position, starts_at=starts_at, ends_at=starts_at + lasts)


class HomeEventSelectionTests(TestCase):
    def setUp(self):
        self.orga = User.objects.create_user("orga", "orga@example.com", PASSWORD)
        self.star = User.objects.create_user("star", "star@example.com", PASSWORD)
        now = timezone.now()
        # Six événements à venir de l'organisateur ordinaire, du plus proche au plus lointain.
        self.near = [make_event(self.orga, title=f"Course {n}", starts_at=now + timedelta(days=n)) for n in range(1, 7)]

    def titles(self):
        return [event.title for event in home_events()]

    def test_nearest_upcoming_events_fill_four_cards(self):
        self.assertEqual(self.titles(), ["Course 1", "Course 2", "Course 3", "Course 4"])
        self.assertEqual({event.home_source for event in home_events()}, {"upcoming"})

    def test_boosted_organizers_come_before_nearer_events(self):
        make_event(self.star, title="Tournoi Boosté", starts_at=timezone.now() + timedelta(days=40))
        boost(self.star)
        events = home_events()
        self.assertEqual([e.title for e in events], ["Tournoi Boosté", "Course 1", "Course 2", "Course 3"])
        self.assertEqual(events[0].home_source, "boosted")
        self.assertTrue(events[0].is_boosted)

    def test_expired_or_cancelled_boost_gives_no_priority(self):
        make_event(self.star, title="Tournoi", starts_at=timezone.now() + timedelta(days=40))
        subscription = boost(self.star)
        subscription.is_cancelled = True
        subscription.save()
        self.assertNotIn("Tournoi", self.titles())

    def test_team_choices_come_first_by_priority_then_boosted_then_nearest(self):
        boosted = make_event(self.star, title="Tournoi Boosté", starts_at=timezone.now() + timedelta(days=30))
        boost(self.star)
        feature(self.near[5], position=2)
        feature(self.near[4], position=1)
        events = home_events()
        self.assertEqual([e.title for e in events], ["Course 5", "Course 6", "Tournoi Boosté", "Course 1"])
        self.assertEqual([e.home_source for e in events], ["manual", "manual", "boosted", "upcoming"])
        self.assertIn(boosted, events)

    def test_never_more_than_four_cards_nor_the_same_event_twice(self):
        for event in self.near[:5]:
            feature(event)
        feature(self.near[0], position=2)  # deuxième mise en avant du même événement
        events = home_events()
        self.assertEqual(len(events), 4)
        self.assertEqual(len({e.pk for e in events}), 4)

    def test_feature_only_counts_during_its_display_period(self):
        scheduled = feature(self.near[5], starts_in=timedelta(days=1))
        expired = feature(self.near[4], starts_in=timedelta(days=-10), lasts=timedelta(days=2))
        self.assertNotIn("Course 6", self.titles())
        self.assertNotIn("Course 5", self.titles())
        self.assertEqual(scheduled.state, FeaturedEvent.State.SCHEDULED)
        self.assertEqual(expired.state, FeaturedEvent.State.EXPIRED)
        # La période commence : l'événement prend la première place, sans autre intervention.
        FeaturedEvent.objects.filter(pk=scheduled.pk).update(starts_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.titles()[0], "Course 6")
        # Elle se termine : il quitte la sélection manuelle et la sélection automatique reprend.
        FeaturedEvent.objects.filter(pk=scheduled.pk).update(ends_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.titles(), ["Course 1", "Course 2", "Course 3", "Course 4"])

    def test_finished_cancelled_draft_or_inactive_events_never_show(self):
        now = timezone.now()
        SportEvent.objects.filter(pk=self.near[0].pk).update(status=SportEvent.Status.CANCELLED)
        SportEvent.objects.filter(pk=self.near[1].pk).update(status=SportEvent.Status.DRAFT)
        SportEvent.objects.filter(pk=self.near[2].pk).update(status=SportEvent.Status.FINISHED)
        past = make_event(self.star, title="Course passée", starts_at=now - timedelta(hours=2))
        feature(past)
        feature(self.near[0])  # mis en avant, mais annulé
        self.star.is_active = False
        self.star.save()
        boost(self.star)
        self.assertEqual(self.titles(), ["Course 4", "Course 5", "Course 6"])

    def test_fewer_than_four_events_gives_fewer_cards(self):
        SportEvent.objects.filter(pk__in=[e.pk for e in self.near[1:]]).delete()
        self.assertEqual(self.titles(), ["Course 1"])
        SportEvent.objects.all().delete()
        self.assertEqual(home_events(), [])

    def test_home_page_shows_the_stacked_cards(self):
        feature(self.near[5])
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "data-event-stack")
        self.assertContains(response, "data-stack-card", count=4)
        self.assertEqual([e.title for e in response.context["events"]][0], "Course 6")
        self.assertContains(response, "Voir et s'inscrire")
        self.assertContains(response, self.near[5].get_absolute_url())

    def test_home_page_without_events_shows_no_empty_card(self):
        SportEvent.objects.all().delete()
        response = self.client.get(reverse("core:home"))
        self.assertNotContains(response, "data-stack-card")
        self.assertContains(response, "Le calendrier se remplit bientôt.")


class HomeEventBackofficeTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.orga = User.objects.create_user("orga", "orga@example.com", PASSWORD)
        self.event = make_event(self.orga, title="Semi-marathon de Douala", city="Douala")
        self.client.force_login(self.staff)

    def test_team_adds_an_event_for_a_duration(self):
        start = timezone.localtime().replace(second=0, microsecond=0)
        response = self.client.post(
            reverse("backoffice:create", args=["evenements-accueil"]),
            {"event": self.event.pk, "position": 1, "starts_at": start.strftime("%Y-%m-%dT%H:%M"), "duration": "3", "ends_at": ""},
        )
        feature = FeaturedEvent.objects.get()
        self.assertRedirects(response, reverse("backoffice:detail", args=["evenements-accueil", feature.pk]))
        self.assertEqual(feature.ends_at - feature.starts_at, timedelta(days=3))
        self.assertEqual(feature.added_by, self.staff)
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.CREATE, actor=self.staff).exists())
        self.assertEqual(home_events()[0].home_source, "manual")

    def test_team_sets_precise_start_and_end(self):
        start = timezone.localtime() + timedelta(days=1)
        end = start + timedelta(hours=36)
        self.client.post(
            reverse("backoffice:create", args=["evenements-accueil"]),
            {"event": self.event.pk, "position": 2, "starts_at": start.strftime("%Y-%m-%dT%H:%M"), "duration": "",
             "ends_at": end.strftime("%Y-%m-%dT%H:%M")},
        )
        feature = FeaturedEvent.objects.get()
        self.assertEqual(feature.state, FeaturedEvent.State.SCHEDULED)
        self.assertEqual(timezone.localtime(feature.ends_at).strftime("%d/%m %H:%M"), end.strftime("%d/%m %H:%M"))

    def test_end_must_follow_start_and_is_required_without_duration(self):
        start = timezone.localtime()
        url = reverse("backoffice:create", args=["evenements-accueil"])
        base = {"event": self.event.pk, "position": 1, "starts_at": start.strftime("%Y-%m-%dT%H:%M"), "duration": ""}
        self.assertEqual(self.client.post(url, {**base, "ends_at": ""}).status_code, 400)
        before = (start - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
        self.assertEqual(self.client.post(url, {**base, "ends_at": before}).status_code, 400)
        self.assertFalse(FeaturedEvent.objects.exists())

    def test_only_published_upcoming_events_can_be_chosen(self):
        cancelled = make_event(self.orga, title="Annulé", status=SportEvent.Status.CANCELLED)
        response = self.client.get(reverse("backoffice:create", args=["evenements-accueil"]))
        self.assertContains(response, "Semi-marathon de Douala")
        self.assertNotContains(response, "Annulé ·")
        start = timezone.localtime().strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("backoffice:create", args=["evenements-accueil"]),
            {"event": cancelled.pk, "position": 1, "starts_at": start, "duration": "7"},
        )
        self.assertEqual(response.status_code, 400)

    def test_list_shows_current_cards_and_filters_expired(self):
        running = feature(self.event)
        old_event = make_event(self.orga, title="Ancienne course", starts_at=timezone.now() + timedelta(days=9))
        expired = feature(old_event, starts_in=timedelta(days=-9), lasts=timedelta(days=1))
        url = reverse("backoffice:list", args=["evenements-accueil"])
        response = self.client.get(url)
        self.assertContains(response, "Sur l’accueil maintenant")
        self.assertContains(response, "Choisi par l&#x27;équipe")
        self.assertContains(response, "Expiré")
        response = self.client.get(url, {"etat": "expired"})
        self.assertEqual([row["obj"] for row in response.context["rows"]], [expired])
        response = self.client.get(url, {"etat": "running"})
        self.assertEqual([row["obj"] for row in response.context["rows"]], [running])

    def test_removing_a_feature_takes_it_off_the_home_page(self):
        other = make_event(self.orga, title="Plus proche", starts_at=timezone.now() + timedelta(hours=5))
        featured = feature(self.event)
        self.assertEqual(home_events()[0], self.event)
        self.client.post(reverse("backoffice:delete", args=["evenements-accueil", featured.pk]), {"confirm": "1"})
        self.assertFalse(FeaturedEvent.objects.exists())
        self.assertEqual(home_events()[0], other)
