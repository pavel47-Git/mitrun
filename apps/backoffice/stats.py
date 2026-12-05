"""
Statistiques du back-office, rubrique par rubrique : utilisateurs et comptes,
communauté, événements, coachs et réservations, espaces sportifs, boutique et
finances.

Règles :
- uniquement des données réelles lues en base (aucune valeur d'exemple) ;
- seuls les rôles, statuts et catégories qui existent dans les modèles ;
- chaque graphique est découpé par période exacte (jour, semaine, mois, année) :
  l'étiquette de chaque barre est calculée ici (« 01/12 », « Sem. 49 »,
  « Déc. 2026 », « 2026 ») et le détail complet part dans l'infobulle.

Lecture seule : rien n'est modifié, aucune règle métier n'est touchée. Les dates
sont regroupées en Python dans le fuseau du site (pas de fonction de date propre
à MySQL ou SQLite).
"""

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.communities.models import Community, CommunityMembership
from apps.core.constants import SPORTS
from apps.core.models import AuditLog
from apps.events.models import EventRegistration, SportEvent
from apps.facilities.models import Facility
from apps.finance.models import BoostSubscription, LedgerEntry, VerificationRequest
from apps.marketplace.models import Order, OrderItem, Product
from apps.messaging.models import Message
from apps.offers.models import Offer, OfferPurchase
from apps.payments.models import Payment
from apps.posts.models import Comment, CommentLike, Post, PostLike, Story, StoryReaction
from apps.professional_profiles.models import (
    CoachProfile,
    FacilityManagerProfile,
    OrganizerProfile,
    SellerProfile,
)

from . import insights

User = get_user_model()

KPI_DAYS = 30
PERIODS = (("jour", "Jour"), ("semaine", "Semaine"), ("mois", "Mois"), ("annee", "Année"))
PERIOD_KEYS = {key for key, _ in PERIODS}
DEFAULT_PERIOD = "jour"
SPAN = {"jour": 30, "semaine": 12, "mois": 12, "annee": 5}
SPAN_TEXT = {"jour": "30 derniers jours", "semaine": "12 dernières semaines", "mois": "12 derniers mois",
             "annee": "5 dernières années"}
X_TITLE = {"jour": "Jour", "semaine": "Semaine", "mois": "Mois", "annee": "Année"}
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre")
MONTHS_SHORT = ("Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc.")
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

HELD_BOOKINGS = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.COMPLETED) | Q(
    status=Booking.Status.PENDING, paid_at__isnull=False
)
PAID_PURCHASES = (OfferPurchase.Status.ACTIVE, OfferPurchase.Status.EXHAUSTED, OfferPurchase.Status.EXPIRED)
SOLD_ORDERS = insights.SOLD_ORDERS


def clean_period(value) -> str:
    return value if value in PERIOD_KEYS else DEFAULT_PERIOD


def _int(value) -> int:
    return int(value or 0)


def _share(part, total) -> int:
    return round(part * 100 / total) if total else 0


def _delta(current, previous):
    return insights._delta(current, previous)


# --- Axe des périodes -----------------------------------------------------------------------------


@dataclass
class Axis:
    period: str
    starts: list  # premier jour de chaque barre
    labels: list  # étiquette exacte sous la barre
    titles: list  # détail complet (infobulle)

    @property
    def since(self) -> datetime:
        return timezone.make_aware(datetime.combine(self.starts[0], time.min))

    def index(self, moment) -> int | None:
        if moment is None:
            return None
        day = timezone.localtime(moment).date() if isinstance(moment, datetime) else moment
        position = bisect_right(self.starts, day) - 1
        if position < 0 or day > self.end:
            return None
        return position

    @property
    def end(self) -> date:
        return timezone.localdate()

    def counts(self, moments) -> list[int]:
        values = [0] * len(self.starts)
        for moment in moments:
            position = self.index(moment)
            if position is not None:
                values[position] += 1
        return values

    def sums(self, rows) -> list[int]:
        totals = [Decimal(0)] * len(self.starts)
        for moment, value in rows:
            position = self.index(moment)
            if position is not None:
                totals[position] += Decimal(value or 0)
        return [_int(total) for total in totals]


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _month_start(day: date, back: int = 0) -> date:
    month = day.month - 1 - back
    return date(day.year + month // 12, month % 12 + 1, 1)


def axis(period: str, today: date | None = None) -> Axis:
    period = clean_period(period)
    today = today or timezone.localdate()
    count = SPAN[period]
    starts, labels, titles = [], [], []
    if period == "jour":
        for offset in range(count - 1, -1, -1):
            day = today - timedelta(days=offset)
            starts.append(day)
            labels.append(f"{day:%d/%m}")
            titles.append(f"{WEEKDAYS[day.weekday()].capitalize()} {day.day} {MONTHS[day.month - 1]} {day.year}")
    elif period == "semaine":
        current = _week_start(today)
        for offset in range(count - 1, -1, -1):
            start = current - timedelta(weeks=offset)
            end = start + timedelta(days=6)
            starts.append(start)
            labels.append(f"Sem. {start.isocalendar().week}")
            titles.append(f"Semaine {start.isocalendar().week} · du {start:%d/%m} au {end:%d/%m/%Y}")
    elif period == "mois":
        for offset in range(count - 1, -1, -1):
            start = _month_start(today, offset)
            starts.append(start)
            labels.append(f"{MONTHS_SHORT[start.month - 1]} {start.year}")
            titles.append(f"{MONTHS[start.month - 1].capitalize()} {start.year}")
    else:
        for offset in range(count - 1, -1, -1):
            start = date(today.year - offset, 1, 1)
            starts.append(start)
            labels.append(str(start.year))
            titles.append(f"Année {start.year}")
    return Axis(period, starts, labels, titles)


def chart(ax: Axis, series: list[dict], *, unit: str, y_title: str, kind: str = "time") -> dict:
    """Données d'un graphique à colonnes (lues par static/js/modules/charts.js, columnChart)."""
    return {
        "type": "columns",
        "labels": ax.labels,
        "titles": ax.titles,
        "series": series,
        "unit": unit,
        "x_title": X_TITLE[ax.period],
        "y_title": y_title,
        # La dernière période (aujourd'hui, cette semaine…) n'est pas terminée : le graphique l'entoure de pointillés.
        "current": kind == "time",
    }


def pie(segments: list[dict], *, unit: str, caption: str) -> dict:
    """Données d'un diagramme circulaire (static/js/modules/charts.js, pieChart).

    segments : [{label, value, tone, url?}] ; les parts nulles sont gardées dans la légende.
    """
    return {
        "type": "pie",
        "segments": [{**segment, "value": _int(segment["value"])} for segment in segments],
        "unit": unit,
        "caption": caption,
    }


def category_chart(rows: list[tuple[str, int]], *, unit: str, x_title: str, y_title: str, tone: str = "lime") -> dict:
    return {
        "type": "columns",
        "labels": [label for label, _ in rows],
        "titles": [label for label, _ in rows],
        "series": [{"label": y_title, "values": [value for _, value in rows], "tone": tone}],
        "unit": unit,
        "x_title": x_title,
        "y_title": y_title,
    }


def _windows():
    now = timezone.now()
    current = now - timedelta(days=KPI_DAYS)
    return now, current, current - timedelta(days=KPI_DAYS)


def _new(queryset, field: str) -> tuple[int, int | None]:
    """Nouveaux sur 30 jours et évolution par rapport aux 30 jours d'avant."""
    _, current, previous = _windows()
    now_count = queryset.filter(**{f"{field}__gte": current}).count()
    before = queryset.filter(**{f"{field}__gte": previous, f"{field}__lt": current}).count()
    return now_count, _delta(now_count, before)


def _list_url(section: str, **params) -> str:
    url = reverse("backoffice:list", args=[section])
    if params:
        url += "?" + "&".join(f"{key}={value}" for key, value in params.items())
    return url


def _status_rows(queryset, choices, field="status", section="", tones=None) -> list[dict]:
    counts = {row[field]: row["n"] for row in queryset.values(field).annotate(n=Count("id"))}
    total = sum(counts.values())
    return [
        {
            "label": str(label),
            "count": counts.get(value, 0),
            "share": _share(counts.get(value, 0), total),
            "url": _list_url(section, **{field: value}) if section else "",
        }
        for value, label in choices
    ]


# --- Utilisateurs et comptes ----------------------------------------------------------------------

ACCOUNT_TYPES = (
    ("sportif", "Sportifs (membres)"),
    ("coach", "Coachs"),
    ("gestionnaire", "Gestionnaires d'espace"),
    ("vendeur", "Vendeurs"),
    ("organisateur", "Organisateurs"),
    ("equipe", "Équipe MITRUN (staff / admin)"),
    ("booster", "Comptes Booster actifs"),
    ("verifie", "Badges Vérifié actifs"),
)
PRO_PROFILES = {
    "coach": CoachProfile,
    "gestionnaire": FacilityManagerProfile,
    "vendeur": SellerProfile,
    "organisateur": OrganizerProfile,
}


def _active_boost_users():
    now = timezone.now()
    return BoostSubscription.objects.filter(is_cancelled=False, starts_at__lte=now, ends_at__gt=now).values("user_id")


def _active_verified_users():
    now = timezone.now()
    return VerificationRequest.objects.filter(
        status=VerificationRequest.Status.APPROVED, starts_at__lte=now, ends_at__gt=now
    ).values("user_id")


def account_queryset(queryset, kind: str):
    """Filtre des membres par type de compte (utilisé par la liste « Membres »)."""
    if kind in PRO_PROFILES:
        model = PRO_PROFILES[kind]
        return queryset.filter(pk__in=model.objects.filter(is_active=True).values("user_id"))
    if kind == "sportif":
        return queryset.filter(is_staff=False).exclude(pk__in=insights.pro_user_ids())
    if kind == "equipe":
        return queryset.filter(Q(is_staff=True) | Q(is_superuser=True))
    if kind == "booster":
        return queryset.filter(pk__in=_active_boost_users())
    if kind == "verifie":
        return queryset.filter(pk__in=_active_verified_users())
    return queryset


def account_types() -> list[dict]:
    users = User.objects.all()
    total = users.count()
    rows = []
    for key, label in ACCOUNT_TYPES:
        accounts = account_queryset(users, key)
        count = accounts.count()
        if key in PRO_PROFILES:
            new, delta = _new(PRO_PROFILES[key].objects.filter(is_active=True), "validated_at")
            new_label = "validés sur 30 j"
        elif key == "booster":
            new, delta = _new(BoostSubscription.objects.filter(is_cancelled=False), "created_at")
            new_label = "achats sur 30 j"
        elif key == "verifie":
            new, delta = _new(VerificationRequest.objects.filter(status=VerificationRequest.Status.APPROVED), "reviewed_at")
            new_label = "accordés sur 30 j"
        else:
            new, delta = _new(accounts, "date_joined")
            new_label = "inscrits sur 30 j"
        rows.append({
            "key": key,
            "label": label,
            "count": count,
            "share": _share(count, total),
            "new": new,
            "new_label": new_label,
            "delta": delta,
            "url": _list_url("membres", compte=key),
        })
    return rows


# Répartition sans doublon pour le diagramme circulaire : chaque compte compte une seule fois,
# selon son activité principale (équipe d'abord, puis la première activité pro active).
ACCOUNT_SPLIT = (
    ("sportif", "Sportifs", "lime"),
    ("coach", "Coachs", "violet"),
    ("gestionnaire", "Gestionnaires d'espace", "amber"),
    ("vendeur", "Vendeurs", "sky"),
    ("organisateur", "Organisateurs", "coral"),
    ("equipe", "Équipe MITRUN", "pearl"),
)


def account_split() -> list[dict]:
    users = User.objects.all()
    total = users.count()
    taken = set(users.filter(Q(is_staff=True) | Q(is_superuser=True)).values_list("pk", flat=True))
    counts = {"equipe": len(taken)}
    for key in ("coach", "gestionnaire", "vendeur", "organisateur"):
        ids = set(PRO_PROFILES[key].objects.filter(is_active=True).values_list("user_id", flat=True)) - taken
        counts[key] = len(ids)
        taken |= ids
    counts["sportif"] = max(total - len(taken), 0)
    return [
        {"label": label, "value": counts[key], "tone": tone, "url": _list_url("membres", compte=key)}
        for key, label, tone in ACCOUNT_SPLIT
    ]


def users(period: str) -> dict:
    ax = axis(period)
    now, current, _ = _windows()
    people = User.objects.all()
    total = people.count()
    new, new_delta = _new(people, "date_joined")
    active = people.filter(last_login__gte=current).count()
    never = people.filter(last_login__isnull=True).count()
    disabled = people.filter(is_active=False).count()
    signups = ax.counts(people.filter(date_joined__gte=ax.since).values_list("date_joined", flat=True))
    logins = ax.counts(
        AuditLog.objects.filter(action=AuditLog.Action.LOGIN, created_at__gte=ax.since).values_list("created_at", flat=True)
    )
    roles = dict(User.Role.choices)
    recent = [
        {"user": user, "role": roles.get(user.role, user.role), "at": user.last_login}
        for user in people.filter(last_login__isnull=False).order_by("-last_login")[:8]
    ]
    types = account_types()
    return {
        "key": "utilisateurs",
        "title": "Utilisateurs et comptes",
        "intro": "Comptes, inscriptions et connexions. « Actif » : connecté au moins une fois ces 30 derniers jours.",
        "kpis": [
            {"label": "Comptes au total", "value": total, "extra": f"{disabled} désactivé{'s' if disabled > 1 else ''}",
             "url": _list_url("membres"), "tone": "lime"},
            {"label": "Nouveaux (30 j)", "value": new, "delta": new_delta, "url": _list_url("membres", periode="30")},
            {"label": "Actifs (30 j)", "value": active, "extra": f"{_share(active, total)} % des comptes", "tone": "violet"},
            {"label": "Inactifs (30 j)", "value": total - active,
             "extra": f"dont {never} jamais connecté{'s' if never > 1 else ''}", "tone": "amber"},
        ],
        "charts": [
            {"key": "signups", "title": "Inscriptions", "caption": f"Nouveaux comptes · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Inscriptions", "values": signups, "tone": "lime"}],
                           unit="inscription(s)", y_title="Inscriptions")},
            {"key": "logins", "title": "Connexions", "caption": f"Connexions réussies (journal d'audit) · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Connexions", "values": logins, "tone": "violet"}],
                           unit="connexion(s)", y_title="Connexions")},
            {"key": "types", "title": "Types de comptes", "caption": "Nombre de comptes par type (un pro peut cumuler plusieurs activités)",
             "spec": category_chart([(row["label"].split(" (")[0], row["count"]) for row in types],
                                    unit="compte(s)", x_title="Type de compte", y_title="Comptes", tone="amber"),
             "wide": True},
        ],
        "account_types": types,
        "recent": recent,
        "totals": {"signups": sum(signups), "logins": sum(logins)},
    }


# --- Communauté -----------------------------------------------------------------------------------


def community(period: str) -> dict:
    ax = axis(period)
    now, current, _ = _windows()
    posts, comments, stories = Post.objects.all(), Comment.objects.all(), Story.objects.all()
    reactions_total = PostLike.objects.count() + CommentLike.objects.count() + StoryReaction.objects.count()
    authors = set(posts.filter(created_at__gte=current).values_list("author_id", flat=True))
    authors |= set(comments.filter(created_at__gte=current).values_list("author_id", flat=True))
    authors |= set(stories.filter(created_at__gte=current).values_list("author_id", flat=True))
    authors |= set(PostLike.objects.filter(created_at__gte=current).values_list("user_id", flat=True))
    authors.discard(None)
    since = ax.since
    series_posts = ax.counts(posts.filter(created_at__gte=since).values_list("created_at", flat=True))
    series_comments = ax.counts(comments.filter(created_at__gte=since).values_list("created_at", flat=True))
    series_stories = ax.counts(stories.filter(created_at__gte=since).values_list("created_at", flat=True))
    series_reactions = [
        a + b + c
        for a, b, c in zip(
            ax.counts(PostLike.objects.filter(created_at__gte=since).values_list("created_at", flat=True)),
            ax.counts(CommentLike.objects.filter(created_at__gte=since).values_list("created_at", flat=True)),
            ax.counts(StoryReaction.objects.filter(created_at__gte=since).values_list("created_at", flat=True)),
        )
    ]
    new_posts, posts_delta = _new(posts, "created_at")
    groups = Community.objects.filter(is_active=True).annotate(
        n=Count("memberships", filter=Q(memberships__status=CommunityMembership.Status.ACTIVE))
    ).order_by("-n", "name")[:5]
    return {
        "key": "communaute",
        "title": "Communauté",
        "intro": "Publications, stories, commentaires et réactions. « Membres actifs » : ont publié, commenté ou aimé ces 30 derniers jours.",
        "kpis": [
            {"label": "Publications", "value": posts.count(), "extra": f"+{new_posts} sur 30 j", "delta": posts_delta,
             "url": _list_url("publications"), "tone": "lime"},
            {"label": "Stories", "value": stories.count(), "extra": f"{stories.filter(expires_at__gt=now).count()} visibles maintenant",
             "url": _list_url("stories")},
            {"label": "Commentaires", "value": comments.count(), "url": _list_url("commentaires")},
            {"label": "Réactions", "value": reactions_total, "extra": "j'aime et réactions aux stories", "tone": "violet"},
            {"label": "Membres actifs (30 j)", "value": len(authors), "tone": "amber"},
            {"label": "Communautés actives", "value": Community.objects.filter(is_active=True).count(),
             "extra": f"{Message.objects.filter(created_at__gte=current).count()} messages sur 30 j", "url": _list_url("communautes")},
        ],
        "charts": [
            {"key": "activity", "title": "Activité de la communauté", "caption": f"Contenus publiés · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [
                 {"label": "Publications", "values": series_posts, "tone": "lime"},
                 {"label": "Commentaires", "values": series_comments, "tone": "violet"},
                 {"label": "Stories", "values": series_stories, "tone": "amber"},
             ], unit="", y_title="Contenus"), "wide": True},
            {"key": "reactions", "title": "Réactions", "caption": f"J'aime et réactions · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Réactions", "values": series_reactions, "tone": "violet"}],
                           unit="réaction(s)", y_title="Réactions")},
        ],
        "tables": [
            {"title": "Communautés les plus suivies", "columns": ["Communauté", "Membres actifs"],
             "rows": [[group.name, group.n] for group in groups], "empty": "Aucune communauté active."},
        ],
        "totals": {"contents": sum(series_posts) + sum(series_comments) + sum(series_stories), "reactions": sum(series_reactions)},
    }


# --- Événements -----------------------------------------------------------------------------------


def events(period: str) -> dict:
    ax = axis(period)
    now = timezone.now()
    all_events = SportEvent.objects.all()
    upcoming = all_events.filter(status=SportEvent.Status.PUBLISHED, starts_at__gte=now).count()
    finished = all_events.filter(
        Q(status=SportEvent.Status.FINISHED) | Q(status=SportEvent.Status.PUBLISHED, starts_at__lt=now)
    ).count()
    confirmed = EventRegistration.objects.filter(status=EventRegistration.Status.CONFIRMED)
    series = ax.counts(confirmed.filter(created_at__gte=ax.since).values_list("created_at", flat=True))
    created = ax.counts(all_events.filter(created_at__gte=ax.since).values_list("created_at", flat=True))
    new_regs, regs_delta = _new(confirmed, "created_at")
    top = (
        all_events.annotate(n=Count("registrations", filter=Q(registrations__status=EventRegistration.Status.CONFIRMED)))
        .filter(n__gt=0)
        .order_by("-n", "starts_at")[:5]
    )
    return {
        "key": "evenements",
        "title": "Événements",
        "intro": "« À venir » : publiés, date future. « Terminés » : marqués terminés ou publiés avec une date passée.",
        "kpis": [
            {"label": "Événements au total", "value": all_events.count(), "url": _list_url("evenements"), "tone": "lime"},
            {"label": "À venir", "value": upcoming, "url": _list_url("evenements", status=SportEvent.Status.PUBLISHED)},
            {"label": "Terminés", "value": finished, "url": _list_url("evenements", status=SportEvent.Status.FINISHED)},
            {"label": "Inscriptions confirmées", "value": confirmed.count(), "extra": f"+{new_regs} sur 30 j",
             "delta": regs_delta, "tone": "violet"},
        ],
        "statuses": _status_rows(all_events, SportEvent.Status.choices, section="evenements"),
        "charts": [
            {"key": "registrations", "title": "Participations", "caption": f"Inscriptions confirmées · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Inscriptions", "values": series, "tone": "violet"}],
                           unit="inscription(s)", y_title="Inscriptions")},
            {"key": "created", "title": "Événements créés", "caption": f"Nouveaux événements · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Événements", "values": created, "tone": "lime"}],
                           unit="événement(s)", y_title="Événements")},
        ],
        "tables": [
            {"title": "Événements les plus populaires", "columns": ["Événement", "Date", "Inscrits", "Remplissage"],
             "rows": [[event.title, f"{timezone.localtime(event.starts_at):%d/%m/%Y}", event.n,
                       f"{_share(event.n, event.capacity)} %"] for event in top],
             "empty": "Aucune inscription confirmée pour l'instant."},
        ],
        "totals": {"registrations": sum(series)},
    }


# --- Coachs et réservations -----------------------------------------------------------------------


def coaches(period: str) -> dict:
    ax = axis(period)
    profiles = CoachProfile.objects.all()
    active = profiles.filter(is_active=True)
    disciplines = Counter()
    for codes, main in active.values_list("disciplines", "discipline"):
        for code in set(codes or ([main] if main else [])):
            disciplines[code] += 1
    labels = dict(SPORTS)
    purchases = OfferPurchase.objects.filter(offer__activity=Offer.Activity.COACH)
    paid = purchases.filter(status__in=PAID_PURCHASES)
    series = ax.counts(paid.filter(created_at__gte=ax.since).values_list("created_at", flat=True))
    new_paid, paid_delta = _new(paid, "created_at")
    top = (
        paid.values("offer__owner__username")
        .annotate(n=Count("id"), total=Sum("price"))
        .order_by("-n", "-total")[:5]
    )
    return {
        "key": "coachs",
        "title": "Coachs et réservations",
        "intro": "Les réservations d'un coach sont les forfaits et abonnements payés sur ses offres.",
        "kpis": [
            {"label": "Coachs inscrits", "value": profiles.count(), "url": _list_url("profils-coachs"), "tone": "lime"},
            {"label": "Coachs actifs", "value": active.count(), "url": _list_url("profils-coachs", is_active="1")},
            {"label": "Disciplines proposées", "value": len(disciplines), "extra": f"sur {len(labels)} au catalogue", "tone": "violet"},
            {"label": "Réservations payées", "value": paid.count(), "extra": f"+{new_paid} sur 30 j", "delta": paid_delta,
             "url": _list_url("souscriptions"), "tone": "amber"},
        ],
        "statuses": _status_rows(purchases, OfferPurchase.Status.choices, section="souscriptions"),
        "charts": [
            {"key": "bookings", "title": "Réservations de coachs", "caption": f"Forfaits et abonnements payés · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Réservations", "values": series, "tone": "violet"}],
                           unit="réservation(s)", y_title="Réservations")},
            {"key": "disciplines", "title": "Coachs par discipline", "caption": "Coachs actifs proposant chaque discipline",
             "spec": category_chart([(labels.get(code, code), n) for code, n in disciplines.most_common(12)],
                                    unit="coach(s)", x_title="Discipline", y_title="Coachs", tone="lime")},
        ],
        "tables": [
            {"title": "Coachs les plus sollicités", "columns": ["Coach", "Réservations", "Montant"],
             "rows": [[f"@{row['offer__owner__username']}", row["n"], f"{_int(row['total']):,} XAF".replace(",", " ")] for row in top],
             "empty": "Aucune réservation de coach pour l'instant."},
        ],
        "totals": {"bookings": sum(series)},
    }


# --- Espaces sportifs -----------------------------------------------------------------------------


def facilities(period: str) -> dict:
    ax = axis(period)
    places = Facility.objects.all()
    published = places.filter(status=Facility.Status.PUBLISHED)
    bookings = Booking.objects.all()
    held = bookings.filter(HELD_BOOKINGS)
    series = ax.counts(held.filter(created_at__gte=ax.since).values_list("created_at", flat=True))
    hours = ax.sums(held.filter(created_at__gte=ax.since).values_list("created_at", "hours"))
    new_held, held_delta = _new(held, "created_at")
    top = (
        places.annotate(n=Count("bookings", filter=HELD_BOOKINGS_REL), h=Sum("bookings__hours", filter=HELD_BOOKINGS_REL))
        .filter(n__gt=0)
        .order_by("-n", "-h")[:5]
    )
    kinds = dict(Facility.Kind.choices)
    by_kind = [(kinds.get(row["kind"], row["kind"]), row["n"])
               for row in published.values("kind").annotate(n=Count("id")).order_by("-n")]
    by_city = [(row["city"], row["n"]) for row in published.values("city").annotate(n=Count("id")).order_by("-n", "city")[:12]]
    return {
        "key": "espaces",
        "title": "Espaces sportifs",
        "intro": "« Actifs » : publiés et visibles. Une réservation compte quand elle est payée, confirmée ou terminée.",
        "kpis": [
            {"label": "Espaces enregistrés", "value": places.count(), "url": _list_url("espaces"), "tone": "lime"},
            {"label": "Espaces actifs", "value": published.count(), "extra": f"{places.count() - published.count()} brouillon(s)",
             "url": _list_url("espaces", status=Facility.Status.PUBLISHED)},
            {"label": "Réservations", "value": held.count(), "extra": f"+{new_held} sur 30 j", "delta": held_delta,
             "url": _list_url("reservations"), "tone": "amber"},
            {"label": "Heures réservées", "value": _int(held.aggregate(v=Sum("hours"))["v"]), "suffix": "h", "tone": "violet"},
        ],
        "statuses": _status_rows(bookings, Booking.Status.choices, section="reservations"),
        "charts": [
            {"key": "bookings", "title": "Réservations", "caption": f"Réservations prises · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [
                 {"label": "Réservations", "values": series, "tone": "amber"},
                 {"label": "Heures", "values": hours, "tone": "violet"},
             ], unit="", y_title="Réservations et heures"), "wide": True},
            {"key": "kinds", "title": "Espaces actifs par catégorie", "caption": "Type d'espace",
             "spec": category_chart(by_kind, unit="espace(s)", x_title="Catégorie", y_title="Espaces", tone="lime")},
            {"key": "cities", "title": "Espaces actifs par ville", "caption": "Les 12 villes les mieux pourvues",
             "spec": category_chart(by_city, unit="espace(s)", x_title="Ville", y_title="Espaces", tone="violet")},
        ],
        "tables": [
            {"title": "Espaces les plus réservés", "columns": ["Espace", "Ville", "Réservations", "Heures"],
             "rows": [[place.name, place.city, place.n, f"{_int(place.h)} h"] for place in top],
             "empty": "Aucune réservation pour l'instant."},
        ],
        "totals": {"bookings": sum(series)},
    }


HELD_BOOKINGS_REL = (
    Q(bookings__status=Booking.Status.CONFIRMED)
    | Q(bookings__status=Booking.Status.COMPLETED)
    | Q(bookings__status=Booking.Status.PENDING, bookings__paid_at__isnull=False)
)


# --- Boutique et commandes ------------------------------------------------------------------------


def shop(period: str) -> dict:
    ax = axis(period)
    orders = Order.objects.all()
    sold = orders.filter(status__in=SOLD_ORDERS)
    rows = list(sold.filter(paid_at__gte=ax.since).values_list("paid_at", "total"))
    sales = ax.sums(rows)
    count = ax.counts(moment for moment, _ in rows)
    available = Product.objects.filter(is_visible=True, stock__gt=0, shop__is_active=True)
    agg = sold.aggregate(total=Sum("total"), n=Count("id"))
    new_orders, orders_delta = _new(sold, "paid_at")
    top = list(
        OrderItem.objects.filter(order__status__in=SOLD_ORDERS)
        .values("name")
        .annotate(qty=Sum("quantity"))
        .order_by("-qty", "name")[:8]
    )
    return {
        "key": "boutique",
        "title": "Boutique et commandes",
        "intro": "Une vente compte quand la commande est payée, expédiée ou livrée.",
        "kpis": [
            {"label": "Produits disponibles", "value": available.count(),
             "extra": f"sur {Product.objects.count()} produit(s)", "url": _list_url("produits", is_visible="1"), "tone": "lime"},
            {"label": "Commandes vendues", "value": agg["n"] or 0, "extra": f"+{new_orders} sur 30 j", "delta": orders_delta,
             "url": _list_url("commandes")},
            {"label": "Ventes", "value": _int(agg["total"]), "suffix": "XAF", "tone": "violet"},
            {"label": "À expédier", "value": orders.filter(status=Order.Status.PAID).count(),
             "url": _list_url("commandes", status=Order.Status.PAID), "tone": "amber"},
        ],
        "statuses": _status_rows(orders, Order.Status.choices, section="commandes"),
        "charts": [
            {"key": "sales", "title": "Évolution des ventes", "caption": f"Montant des commandes payées (XAF) · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Ventes", "values": sales, "tone": "lime"}], unit="XAF", y_title="XAF")},
            {"key": "orders", "title": "Commandes", "caption": f"Nombre de commandes payées · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [{"label": "Commandes", "values": count, "tone": "amber"}], unit="commande(s)", y_title="Commandes")},
            {"key": "top", "title": "Produits les plus vendus", "caption": "Quantités vendues",
             "spec": category_chart([(row["name"][:28], _int(row["qty"])) for row in top],
                                    unit="article(s)", x_title="Produit", y_title="Quantité", tone="violet"), "wide": True},
        ],
        "totals": {"sales": sum(sales), "orders": sum(count)},
    }


# --- Finances -------------------------------------------------------------------------------------


def finances(period: str) -> dict:
    ax = axis(period)
    data = insights.finances()
    paid = Payment.objects.filter(status=Payment.Status.SUCCEEDED, paid_at__gte=ax.since)
    ledger = LedgerEntry.objects.filter(refunded_at__isnull=True, created_at__gte=ax.since)
    revenue = ax.sums(paid.values_list("paid_at", "amount"))
    commissions = ax.sums(ledger.values_list("created_at", "commission"))
    labels = dict(Payment.Purpose.choices)
    purposes = [
        (labels.get(row["purpose"], row["purpose"]), _int(row["total"]))
        for row in Payment.objects.filter(status=Payment.Status.SUCCEEDED).values("purpose").annotate(total=Sum("amount")).order_by("-total")
    ]
    return {
        "key": "finances",
        "title": "Finances",
        "intro": "Paiements réussis, commissions conservées (hors remboursements) et moyens de paiement.",
        "kpis": [
            {"label": "Chiffre d'affaires global", "value": data["revenue"], "suffix": "XAF", "delta": data["revenue_delta"],
             "extra": f"{data['revenue_30']:,} XAF sur 30 j".replace(",", " "), "url": _list_url("paiements"), "tone": "lime"},
            {"label": "Commissions", "value": data["commissions"], "suffix": "XAF", "delta": data["commissions_delta"],
             "extra": f"taux moyen {data['take_rate']} %", "url": _list_url("grand-livre"), "tone": "violet"},
            {"label": "Mobile Money", "value": data["mobile_money"], "suffix": "XAF",
             "extra": f"{data['mobile_money_share']} % du chiffre d'affaires", "tone": "amber"},
            {"label": "Remboursés", "value": data["refunded"], "suffix": "XAF", "extra": f"{data['payments']} paiement(s) réussi(s)"},
        ],
        "methods": data["methods"],
        "charts": [
            {"key": "revenue", "title": "Encaissements et commissions", "caption": f"XAF · {SPAN_TEXT[ax.period]}",
             "spec": chart(ax, [
                 {"label": "Encaissements", "values": revenue, "tone": "lime"},
                 {"label": "Commissions", "values": commissions, "tone": "violet"},
             ], unit="XAF", y_title="XAF"), "wide": True},
            {"key": "methods", "title": "Par moyen de paiement", "caption": "XAF encaissés depuis le début",
             "spec": category_chart([(m["label"], m["total"]) for m in data["methods"]],
                                    unit="XAF", x_title="Moyen de paiement", y_title="XAF", tone="amber")},
            {"key": "purposes", "title": "Par objet", "caption": "XAF encaissés depuis le début",
             "spec": category_chart(purposes, unit="XAF", x_title="Objet du paiement", y_title="XAF", tone="lime")},
        ],
        "totals": {"revenue": sum(revenue), "commissions": sum(commissions)},
    }


DOMAINS = {
    "utilisateurs": users,
    "communaute": community,
    "evenements": events,
    "coachs": coaches,
    "espaces": facilities,
    "boutique": shop,
    "finances": finances,
}
DOMAIN_META = (
    ("utilisateurs", "Utilisateurs et comptes", "users"),
    ("communaute", "Communauté", "message"),
    ("evenements", "Événements", "trophy"),
    ("coachs", "Coachs et réservations", "stopwatch"),
    ("espaces", "Espaces sportifs", "map-pin"),
    ("boutique", "Boutique et commandes", "cart"),
    ("finances", "Finances", "shield"),
)


def overview(period: str) -> dict:
    """Tableau de bord général : une carte par rubrique et trois graphiques."""
    ax = axis(period)
    now, current, _ = _windows()
    people = User.objects.all()
    new_users, users_delta = _new(people, "date_joined")
    fin = insights.finances()
    posts_new, posts_delta = _new(Post.objects.all(), "created_at")
    regs_new, regs_delta = _new(EventRegistration.objects.filter(status=EventRegistration.Status.CONFIRMED), "created_at")
    coach_paid = OfferPurchase.objects.filter(offer__activity=Offer.Activity.COACH, status__in=PAID_PURCHASES)
    coach_new, coach_delta = _new(coach_paid, "created_at")
    held = Booking.objects.filter(HELD_BOOKINGS)
    held_new, held_delta = _new(held, "created_at")
    sold = Order.objects.filter(status__in=SOLD_ORDERS)
    sold_new, sold_delta = _new(sold, "paid_at")
    cards = [
        {"key": "utilisateurs", "label": "Utilisateurs", "value": people.count(), "unit": "comptes",
         "extra": f"+{new_users} sur 30 j · {people.filter(last_login__gte=current).count()} actifs", "delta": users_delta, "tone": "white"},
        {"key": "communaute", "label": "Communauté", "value": Post.objects.count(), "unit": "publications",
         "extra": f"+{posts_new} sur 30 j · {Story.objects.count()} stories", "delta": posts_delta, "tone": "violet"},
        {"key": "evenements", "label": "Événements", "value": SportEvent.objects.filter(status=SportEvent.Status.PUBLISHED, starts_at__gte=now).count(),
         "unit": "à venir", "extra": f"+{regs_new} inscriptions sur 30 j", "delta": regs_delta, "tone": "white"},
        {"key": "coachs", "label": "Coachs", "value": CoachProfile.objects.filter(is_active=True).count(), "unit": "actifs",
         "extra": f"+{coach_new} réservations sur 30 j", "delta": coach_delta, "tone": "white"},
        {"key": "espaces", "label": "Espaces sportifs", "value": Facility.objects.filter(status=Facility.Status.PUBLISHED).count(),
         "unit": "actifs", "extra": f"+{held_new} réservations sur 30 j", "delta": held_delta, "tone": "amber"},
        {"key": "boutique", "label": "Boutique", "value": Product.objects.filter(is_visible=True, stock__gt=0, shop__is_active=True).count(),
         "unit": "produits disponibles", "extra": f"+{sold_new} commandes sur 30 j", "delta": sold_delta, "tone": "white"},
    ]
    for card in cards:
        card["url"] = reverse("backoffice:stats", args=[card["key"]])
    signups = ax.counts(people.filter(date_joined__gte=ax.since).values_list("date_joined", flat=True))
    contents = [
        a + b + c for a, b, c in zip(
            ax.counts(Post.objects.filter(created_at__gte=ax.since).values_list("created_at", flat=True)),
            ax.counts(Comment.objects.filter(created_at__gte=ax.since).values_list("created_at", flat=True)),
            ax.counts(Story.objects.filter(created_at__gte=ax.since).values_list("created_at", flat=True)),
        )
    ]
    revenue = ax.sums(Payment.objects.filter(status=Payment.Status.SUCCEEDED, paid_at__gte=ax.since).values_list("paid_at", "amount"))
    commissions = ax.sums(LedgerEntry.objects.filter(refunded_at__isnull=True, created_at__gte=ax.since).values_list("created_at", "commission"))
    activity = [
        a + b + c for a, b, c in zip(
            ax.counts(EventRegistration.objects.filter(status=EventRegistration.Status.CONFIRMED, created_at__gte=ax.since).values_list("created_at", flat=True)),
            ax.counts(held.filter(created_at__gte=ax.since).values_list("created_at", flat=True)),
            ax.counts(coach_paid.filter(created_at__gte=ax.since).values_list("created_at", flat=True)),
        )
    ]
    return {
        "cards": cards,
        "finances": fin,
        "account_types": account_types(),
        "charts": {
            "signups": chart(ax, [{"label": "Inscriptions", "values": signups, "tone": "lime"}], unit="inscription(s)", y_title="Inscriptions"),
            "contents": chart(ax, [{"label": "Contenus publiés", "values": contents, "tone": "violet"}], unit="contenu(s)", y_title="Contenus"),
            "activity": chart(ax, [{"label": "Inscriptions, réservations et coachings", "values": activity, "tone": "amber"}],
                              unit="", y_title="Réservations"),
            "revenue": chart(ax, [
                {"label": "Encaissements", "values": revenue, "tone": "lime"},
                {"label": "Commissions", "values": commissions, "tone": "violet"},
            ], unit="XAF", y_title="XAF"),
        },
        "span": SPAN_TEXT[ax.period],
    }


def domain(key: str, period: str) -> dict:
    data = DOMAINS[key](clean_period(period))
    data["period"] = clean_period(period)
    data["span"] = SPAN_TEXT[data["period"]]
    return data


def csv_rows(data: dict):
    """Rapport CSV d'une rubrique : chiffres clés puis chaque graphique, période par période."""
    yield ["Rubrique", data["title"]]
    yield ["Période", data["span"]]
    yield []
    yield ["Chiffre clé", "Valeur"]
    for kpi in data["kpis"]:
        yield [kpi["label"], f"{kpi['value']}{(' ' + kpi['suffix']) if kpi.get('suffix') else ''}"]
    for item in data["charts"]:
        spec = item["spec"]
        yield []
        yield [item["title"]]
        yield [spec["x_title"], *[serie["label"] for serie in spec["series"]]]
        for index, title in enumerate(spec["titles"]):
            yield [title, *[serie["values"][index] for serie in spec["series"]]]
    for table in data.get("tables", []):
        yield []
        yield [table["title"]]
        yield table["columns"]
        yield from table["rows"]
