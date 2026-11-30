from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.facilities.models import Facility
from apps.finance.models import BoostSubscription, VerificationRequest
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment, create_payment
from apps.professional_profiles.models import CoachProfile
from apps.reviews.models import Review
from apps.reviews.services import summary

User = get_user_model()
PASSWORD = "Sport!Douala2026"


class ReviewTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user("coachpaul", "paul@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="football", experience_years=6, zone="Akwa")
        self.fan = User.objects.create_user("fan", "fan@example.com", PASSWORD)
        self.url = reverse("reviews:submit", args=["coach", self.coach.pk])

    def test_member_reviews_a_coach_once_and_can_update(self):
        self.client.force_login(self.fan)
        self.client.post(self.url, {"rating": 4, "comment": "Très pédagogue."})
        self.client.post(self.url, {"rating": 5, "comment": "Encore mieux."})
        review = Review.objects.get()
        self.assertEqual((review.rating, review.comment, review.pro), (5, "Encore mieux.", self.coach))
        self.assertEqual(Notification.objects.filter(recipient=self.coach, kind="review_received").count(), 1)

    def test_rating_must_be_between_1_and_5(self):
        self.client.force_login(self.fan)
        self.client.post(self.url, {"rating": 9})
        self.assertFalse(Review.objects.exists())

    def test_pro_cannot_review_himself(self):
        self.client.force_login(self.coach)
        self.client.post(self.url, {"rating": 5})
        self.assertFalse(Review.objects.exists())

    def test_visitor_is_sent_to_login(self):
        response = self.client.post(self.url, {"rating": 5})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Review.objects.exists())

    def test_verified_client_flag(self):
        payment = create_payment(payer=self.fan, purpose=Payment.Purpose.SUBSCRIPTION, amount=10000,
                                 description="Séances", beneficiary=self.coach, activity="coach")
        choose_method(payment, "card")
        complete_payment(payment, "success")
        self.client.force_login(self.fan)
        self.client.post(self.url, {"rating": 5})
        self.assertTrue(Review.objects.get().is_verified_client)

    def test_summary_and_profile(self):
        for index, rating in enumerate((5, 4, 4)):
            author = User.objects.create_user(f"auteur{index}", f"a{index}@example.com", PASSWORD)
            Review.objects.create(author=author, pro=self.coach, target_type="coach", target_id=self.coach.pk, rating=rating)
        data = summary("coach", self.coach.pk)
        self.assertEqual((str(data["average"]), data["count"]), ("4.3", 3))
        response = self.client.get(reverse("profiles:detail", args=["coachpaul"]))
        self.assertContains(response, "4,3/5")
        self.assertContains(response, "Avis et notes")
        self.assertContains(response, "Coach football")

    def test_hidden_reviews_are_not_counted(self):
        Review.objects.create(author=self.fan, pro=self.coach, target_type="coach", target_id=self.coach.pk, rating=1, is_hidden=True)
        self.assertEqual(summary("coach", self.coach.pk)["count"], 0)

    def test_author_can_delete(self):
        review = Review.objects.create(author=self.fan, pro=self.coach, target_type="coach", target_id=self.coach.pk, rating=3)
        other = User.objects.create_user("autre", "autre@example.com", PASSWORD)
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse("reviews:delete", args=[review.pk])).status_code, 404)
        self.client.force_login(self.fan)
        self.client.post(reverse("reviews:delete", args=[review.pk]))
        self.assertFalse(Review.objects.exists())

    def test_facility_review(self):
        manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        facility = Facility.objects.create(
            manager=manager, name="Arena", kind="five", description="x", address="x", city="Douala",
            capacity=10, hourly_price=10000, status="published",
        )
        self.client.force_login(self.fan)
        self.client.post(reverse("reviews:submit", args=["facility", facility.pk]), {"rating": 4})
        self.assertEqual(Review.objects.get().pro, manager)
        self.client.force_login(manager)
        self.assertContains(self.client.get(reverse("reviews:mine")), "4,0/5")


class CoachDirectoryTests(TestCase):
    def setUp(self):
        self.users = {}
        for username, discipline, city in (("ali", "football", "Douala"), ("bea", "natation", "Yaoundé"), ("cyr", "football", "Yaoundé")):
            user = User.objects.create_user(username, f"{username}@example.com", PASSWORD)
            CoachProfile.objects.create(user=user, discipline=discipline, city=city, experience_years=3, hourly_rate=8000)
            self.users[username] = user

    def test_card_has_no_price_and_links_to_profile(self):
        response = self.client.get(reverse("profiles:coach_list"))
        self.assertContains(response, reverse("profiles:detail", args=["ali"]))
        self.assertNotContains(response, "8 000")
        self.assertContains(response, "3 coachs")

    def test_filters(self):
        response = self.client.get(reverse("profiles:coach_list"), {"discipline": "football", "ville": "yaoun"})
        coaches = [coach.user.username for coach in response.context["page"].object_list]
        self.assertEqual(coaches, ["cyr"])
        response = self.client.get(reverse("profiles:coach_list"), {"q": "BEA"})
        self.assertEqual([coach.user.username for coach in response.context["page"].object_list], ["bea"])

    def test_suspended_coaches_are_hidden(self):
        CoachProfile.objects.filter(user=self.users["ali"]).update(is_active=False)
        response = self.client.get(reverse("profiles:coach_list"))
        self.assertNotContains(response, reverse("profiles:detail", args=["ali"]))

    def test_boosted_then_verified_coaches_come_first(self):
        now = timezone.now()
        payment = create_payment(payer=self.users["bea"], purpose="booster", amount=2500, description="Booster")
        BoostSubscription.objects.create(user=self.users["bea"], payment=payment, starts_at=now, ends_at=now + timedelta(days=30))
        VerificationRequest.objects.create(user=self.users["cyr"], status="approved", starts_at=now, ends_at=now + timedelta(days=30))
        response = self.client.get(reverse("profiles:coach_list"))
        order = [coach.user.username for coach in response.context["page"].object_list]
        self.assertEqual(order[:2], ["bea", "cyr"])
        self.assertContains(response, "Sponsorisé")
        self.assertContains(response, "Vérifié")
