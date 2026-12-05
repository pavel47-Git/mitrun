"""
Statistiques du back-office : valeurs réelles, périodes exactes sous chaque barre,
types de comptes réellement définis, accès réservé à l'équipe, rapport CSV.
"""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.backoffice import stats
from apps.backoffice.tests.test_insights import PASSWORD, paid
from apps.bookings.models import Booking
from apps.events.models import EventRegistration, SportEvent
from apps.facilities.models import Facility
from apps.finance.models import BoostSubscription
from apps.posts.models import Comment, Post, PostLike, Story
from apps.professional_profiles.models import CoachProfile

User = get_user_model()


class AxisTests(TestCase):
    """L'étiquette de chaque barre est la période exacte, jamais tronquée."""

    def test_days(self):
        ax = stats.axis("jour", today=date(2026, 12, 5))
        self.assertEqual(len(ax.labels), 30)
        self.assertEqual(ax.labels[-1], "05/12")
        self.assertEqual(ax.labels[0], "06/11")
        self.assertEqual(ax.titles[-1], "Samedi 5 décembre 2026")

    def test_weeks_start_on_monday(self):
        ax = stats.axis("semaine", today=date(2026, 12, 5))
        self.assertEqual(len(ax.labels), 12)
        self.assertEqual(ax.starts[-1], date(2026, 11, 30))
        self.assertEqual(ax.labels[-1], "Sem. 49")
        self.assertEqual(ax.titles[-1], "Semaine 49 · du 30/11 au 06/12/2026")

    def test_months_cross_the_year(self):
        ax = stats.axis("mois", today=date(2026, 2, 10))
        self.assertEqual(ax.labels[-1], "Févr. 2026")
        self.assertEqual(ax.labels[-2], "Janv. 2026")
        self.assertEqual(ax.labels[-3], "Déc. 2025")
        self.assertEqual(ax.labels[0], "Mars 2025")

    def test_years_and_unknown_period(self):
        ax = stats.axis("annee", today=date(2026, 12, 5))
        self.assertEqual(ax.labels, ["2022", "2023", "2024", "2025", "2026"])
        self.assertEqual(stats.axis("n'importe quoi").period, "jour")

    def test_bucketing_counts_each_moment_once(self):
        today = timezone.localdate()
        ax = stats.axis("jour", today=today)
        now = timezone.now()
        values = ax.counts([now, now, now - timedelta(days=1), now - timedelta(days=90)])
        self.assertEqual(values[-1], 2)
        self.assertEqual(values[-2], 1)
        self.assertEqual(sum(values), 3)  # trop ancien : hors du graphique


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class StatsDataTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.athlete = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        self.coach = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="football", disciplines=["football", "basketball"])

    def test_account_types_use_real_roles_and_link_to_filtered_lists(self):
        now = timezone.now()
        payment = paid(self.coach, 2500)
        BoostSubscription.objects.create(user=self.coach, payment=payment, starts_at=now - timedelta(days=1),
                                         ends_at=now + timedelta(days=10))
        rows = {row["key"]: row for row in stats.account_types()}
        self.assertEqual([key for key, _ in stats.ACCOUNT_TYPES], list(rows))
        self.assertEqual(rows["sportif"]["count"], 1)
        self.assertEqual(rows["coach"]["count"], 1)
        self.assertEqual(rows["equipe"]["count"], 1)
        self.assertEqual(rows["booster"]["count"], 1)
        self.assertEqual(rows["vendeur"]["count"], 0)
        self.assertEqual(rows["coach"]["share"], 33)
        self.assertEqual(rows["coach"]["url"], reverse("backoffice:list", args=["membres"]) + "?compte=coach")
        # Le lien ouvre bien la liste filtrée.
        self.client.force_login(self.staff)
        response = self.client.get(rows["coach"]["url"])
        self.assertEqual(response.context["total"], 1)
        self.assertContains(response, "coach@example.com")
        self.assertNotContains(response, "sportif@example.com")

    def test_account_split_counts_each_account_once(self):
        # Un membre de l'équipe qui est aussi coach n'est compté qu'une fois (dans « Équipe MITRUN »).
        CoachProfile.objects.create(user=self.staff, discipline="tennis")
        split = {row["label"]: row for row in stats.account_split()}
        self.assertEqual(list(split), [label for _, label, _ in stats.ACCOUNT_SPLIT])
        self.assertEqual(split["Équipe MITRUN"]["value"], 1)
        self.assertEqual(split["Coachs"]["value"], 1)
        self.assertEqual(split["Sportifs"]["value"], 1)
        self.assertEqual(sum(row["value"] for row in split.values()), User.objects.count())
        self.assertEqual(split["Coachs"]["url"], reverse("backoffice:list", args=["membres"]) + "?compte=coach")
        self.assertEqual(len({row["tone"] for row in split.values()}), len(split))  # une couleur par type

    def test_users_page_data(self):
        self.athlete.last_login = timezone.now()
        self.athlete.save(update_fields=["last_login"])
        data = stats.domain("utilisateurs", "jour")
        kpis = {kpi["label"]: kpi["value"] for kpi in data["kpis"]}
        self.assertEqual(kpis["Comptes au total"], 3)
        self.assertEqual(kpis["Actifs (30 j)"], 1)
        self.assertEqual(kpis["Inactifs (30 j)"], 2)
        signups = next(item for item in data["charts"] if item["key"] == "signups")["spec"]
        self.assertEqual(signups["type"], "columns")
        self.assertEqual(signups["series"][0]["values"][-1], 3)
        self.assertEqual(signups["x_title"], "Jour")
        self.assertEqual(data["recent"][0]["user"], self.athlete)

    def test_community_counts_contents_and_reactions(self):
        post = Post.objects.create(author=self.athlete, text="Bonjour")
        Comment.objects.create(post=post, author=self.coach, text="Salut")
        PostLike.objects.create(post=post, user=self.coach)
        Story.objects.create(author=self.athlete, kind="text", text="Go", expires_at=timezone.now() + timedelta(hours=24))
        data = stats.domain("communaute", "semaine")
        kpis = {kpi["label"]: kpi["value"] for kpi in data["kpis"]}
        self.assertEqual(kpis["Publications"], 1)
        self.assertEqual(kpis["Commentaires"], 1)
        self.assertEqual(kpis["Stories"], 1)
        self.assertEqual(kpis["Réactions"], 1)
        self.assertEqual(kpis["Membres actifs (30 j)"], 2)
        activity = next(item for item in data["charts"] if item["key"] == "activity")["spec"]
        self.assertEqual([serie["label"] for serie in activity["series"]], ["Publications", "Commentaires", "Stories"])
        self.assertEqual(activity["labels"][-1][:5], "Sem. ")

    def test_events_upcoming_finished_and_popular(self):
        now = timezone.now()
        common = dict(organizer=self.coach, sport="football", city="Douala", venue="Stade", description="x", capacity=10, price=0)
        upcoming = SportEvent.objects.create(title="Tournoi", slug="tournoi", starts_at=now + timedelta(days=3),
                                             status=SportEvent.Status.PUBLISHED, **common)
        SportEvent.objects.create(title="Ancien", slug="ancien", starts_at=now - timedelta(days=3),
                                  status=SportEvent.Status.FINISHED, **common)
        EventRegistration.objects.create(event=upcoming, member=self.athlete, status=EventRegistration.Status.CONFIRMED)
        data = stats.domain("evenements", "mois")
        kpis = {kpi["label"]: kpi["value"] for kpi in data["kpis"]}
        self.assertEqual(kpis["Événements au total"], 2)
        self.assertEqual(kpis["À venir"], 1)
        self.assertEqual(kpis["Terminés"], 1)
        self.assertEqual(kpis["Inscriptions confirmées"], 1)
        self.assertEqual(data["tables"][0]["rows"][0][0], "Tournoi")
        self.assertEqual(data["tables"][0]["rows"][0][3], "10 %")

    def test_coaches_count_disciplines_from_json_field(self):
        data = stats.domain("coachs", "annee")
        kpis = {kpi["label"]: kpi["value"] for kpi in data["kpis"]}
        self.assertEqual(kpis["Coachs actifs"], 1)
        self.assertEqual(kpis["Disciplines proposées"], 2)
        disciplines = next(item for item in data["charts"] if item["key"] == "disciplines")["spec"]
        self.assertEqual(sorted(disciplines["series"][0]["values"]), [1, 1])

    def test_facilities_bookings_by_status_kind_and_city(self):
        manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        facility = Facility.objects.create(
            manager=manager, name="Five", kind="five", city="Douala", address="x", description="x", capacity=10,
            hourly_price=10000, status=Facility.Status.PUBLISHED,
        )
        start = timezone.now() + timedelta(days=2)
        Booking.objects.create(facility=facility, client=self.athlete, start_at=start, end_at=start + timedelta(hours=2),
                               hours=2, price=20000, status=Booking.Status.CONFIRMED)
        Booking.objects.create(facility=facility, client=self.athlete, start_at=start, end_at=start + timedelta(hours=1),
                               hours=1, price=10000, status=Booking.Status.REFUSED)
        data = stats.domain("espaces", "jour")
        kpis = {kpi["label"]: kpi["value"] for kpi in data["kpis"]}
        self.assertEqual(kpis["Espaces actifs"], 1)
        self.assertEqual(kpis["Réservations"], 1)  # la réservation refusée ne compte pas
        self.assertEqual(kpis["Heures réservées"], 2)
        statuses = {row["label"]: row["count"] for row in data["statuses"]}
        self.assertEqual(statuses["Confirmée"], 1)
        self.assertEqual(statuses["Refusée"], 1)
        kinds = next(item for item in data["charts"] if item["key"] == "kinds")["spec"]
        self.assertEqual(kinds["labels"], ["Terrain de foot à 5"])
        cities = next(item for item in data["charts"] if item["key"] == "cities")["spec"]
        self.assertEqual(cities["labels"], ["Douala"])
        self.assertEqual(data["tables"][0]["rows"][0][:3], ["Five", "Douala", 1])

    def test_finances_keep_existing_figures(self):
        paid(self.athlete, 12000)
        data = stats.domain("finances", "jour")
        kpis = {kpi["label"]: kpi["value"] for kpi in data["kpis"]}
        self.assertEqual(kpis["Chiffre d'affaires global"], 12000)
        self.assertEqual(kpis["Mobile Money"], 12000)
        revenue = next(item for item in data["charts"] if item["key"] == "revenue")["spec"]
        self.assertEqual(revenue["series"][0]["values"][-1], 12000)


class StatsPagesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)

    def test_pages_are_for_the_team_only(self):
        urls = [reverse("backoffice:stats_index")] + [reverse("backoffice:stats", args=[key]) for key in stats.DOMAINS]
        for url in urls:
            self.client.logout()
            self.assertEqual(self.client.get(url).status_code, 302)  # vers la connexion
            self.client.force_login(self.member)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.client.force_login(self.staff)
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_each_page_renders_columns_and_period_filters(self):
        self.client.force_login(self.staff)
        for key in stats.DOMAINS:
            for period, _ in stats.PERIODS:
                response = self.client.get(reverse("backoffice:stats", args=[key]), {"periode": period})
                self.assertEqual(response.context["period"], period)
                self.assertContains(response, 'data-viz-source="bo-stats-charts"')
                self.assertContains(response, 'class="viz viz--columns"')
                self.assertContains(response, f'href="?periode={period}" aria-current="true"')
        self.assertEqual(self.client.get(reverse("backoffice:stats", args=["inconnu"])).status_code, 404)

    def test_csv_report(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("backoffice:stats", args=["utilisateurs"]), {"periode": "mois", "format": "csv"})
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("mitrun-utilisateurs-mois.csv", response["Content-Disposition"])
        text = response.content.decode("utf-8-sig")
        self.assertIn("Utilisateurs et comptes", text)
        self.assertIn("Comptes au total;2", text)
        self.assertIn(f"{stats.MONTHS[timezone.localdate().month - 1].capitalize()} {timezone.localdate().year};2", text)

    def test_dashboard_period_filter_and_menu(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("backoffice:dashboard"), {"periode": "semaine"})
        self.assertEqual(response.context["period"], "semaine")
        self.assertEqual(len(response.context["charts"]["signups"]["labels"]), 12)
        for label in ("Gestion des médias", "Utilisateurs et comptes", "Communauté", "Événements", "Coachs et réservations",
                      "Espaces sportifs", "Boutique et commandes", "Finances", "Statistiques et rapports"):
            self.assertContains(response, label)
        self.assertContains(response, reverse("backoffice:stats", args=["coachs"]))

    def test_dashboard_pie_charts(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("backoffice:dashboard"))
        charts = response.context["charts"]
        self.assertEqual(charts["methods"]["type"], "pie")
        self.assertEqual({segment["tone"] for segment in charts["methods"]["segments"]} - {"lime", "amber", "violet"}, set())
        self.assertEqual(charts["accounts"]["type"], "pie")
        self.assertEqual(sum(segment["value"] for segment in charts["accounts"]["segments"]), 2)
        self.assertContains(response, 'data-viz="methods"')
        self.assertContains(response, 'data-viz="accounts"')
        self.assertContains(response, "Types de comptes · répartition")
