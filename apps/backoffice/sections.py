"""
Les 32 sections du back-office : les 29 du cahier des charges (11.3), plus
« Événements à l'accueil », « Cotisations d'équipe » et « Auteurs (Découvrir Mitrun) »,
dans l'ordre du menu.

Paiements, grand livre, reçus et journal d'audit sont en lecture seule. Ce qui
naît d'un parcours du site (paiement, demande pro, signalement…) ne se crée pas
ici : la section l'explique à la place du bouton « Ajouter ».
"""

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from apps.bookings.models import Booking, TeamCollection
from apps.communities.models import Community
from apps.core.models import AboutAuthor, AuditLog, ContactMessage, FeaturedItem, SiteAsset, SiteBanner
from apps.events.models import FeaturedEvent, SportEvent
from apps.facilities.models import Facility
from apps.finance.models import BoostSubscription, LedgerEntry, Receipt, ReferralReward, VerificationRequest
from apps.marketplace.models import Category, Order, Product, Shop
from apps.offers.models import Offer, OfferPurchase
from apps.payments.models import Payment
from apps.posts.models import Comment, Post, Story
from apps.core.constants import SPORTS
from apps.professional_profiles.forms import CoachProfileStaffForm
from apps.professional_profiles.models import CoachProfile, ProfessionalApplication, discipline_q
from apps.profiles.models import Profile
from apps.reports.models import Report

from . import actions, stats
from .forms import FeaturedEventForm, MemberCreateForm
from .registry import Action, Column, Filter, Section, register

User = get_user_model()

PAID_FLOW = "Créé(e) par le parcours de paiement du site : on le consulte et on le corrige ici, sans le créer."


def _coach_with_discipline(queryset, code):
    return queryset.filter(discipline_q(code))


def _profile_url(user) -> str:
    return reverse("profiles:detail", args=[user.username]) if user else ""


def _excerpt(attr: str, size: int = 70):
    def read(obj):
        text = (getattr(obj, attr, "") or "").strip().replace("\n", " ")
        return text if len(text) <= size else f"{text[: size - 1]}…"

    return read


HIDE = Action("masquer", "Masquer", actions.hide_content, icon="eye-off", style="danger", when=actions.is_visible,
              message_label="Note interne (facultative)")
SHOW = Action("retablir", "Rétablir", actions.show_content, icon="eye", when=actions.is_hidden)


# --- Membres et pros -----------------------------------------------------------------------------

register(Section(
    key="membres", label="Membres", singular="membre", group="membres", icon="users", model=User,
    columns=[
        Column("username", "Pseudo", "title"),
        Column("email", "E-mail"),
        Column(lambda u: u.get_role_display(), "Mode actif"),
        Column("is_active", "Actif", "bool"),
        Column("is_staff", "Équipe", "bool"),
        Column("date_joined", "Inscription", "date"),
    ],
    search=["username", "email", "first_name", "last_name", "phone", "profile__display_name"],
    filters=[
        Filter("compte", "Type de compte", choices=stats.ACCOUNT_TYPES, lookup=stats.account_queryset),
        Filter("role", "Mode"), Filter("is_active", "Actif"), Filter("is_staff", "Équipe"),
    ],
    fields=["username", "email", "phone", "first_name", "last_name", "role", "is_active", "is_staff"],
    create_form_class=MemberCreateForm,
    date_field="date_joined", ordering=("-date_joined",), related=("profile",),
    detail_fields=["username", "email", "phone", "first_name", "last_name", "role", "is_active", "is_staff",
                   "is_superuser", "referral_code", "referred_by", "terms_version", "terms_accepted_at",
                   "date_joined", "last_login"],
    actions=[
        Action("desactiver", "Désactiver le compte", actions.deactivate_member, icon="lock", style="danger",
               when=lambda u: u.is_active, message_label="Motif (interne)"),
        Action("reactiver", "Réactiver le compte", actions.activate_member, icon="check", when=lambda u: not u.is_active),
    ],
    public_url=_profile_url,
    hint="Comptes des sportifs et des pros. Un compte désactivé ne peut plus se connecter ; ses paiements restent.",
))

register(Section(
    key="profils", label="Profils", singular="profil", group="membres", icon="user", model=Profile,
    columns=[
        Column(lambda p: p.display_name or p.user.username, "Nom affiché", "title"),
        Column("user", "Membre", "user"),
        Column("city", "Ville"),
        Column("avatar", "Photo", "image"),
        Column("updated_at", "Modifié", "date"),
    ],
    search=["display_name", "user__username", "city", "bio"],
    fields=["display_name", "bio", "city", "country", "website", "avatar", "banner"],
    can_create=False, create_note="Chaque membre reçoit son profil à l'inscription.",
    date_field="updated_at", ordering=("-updated_at",), related=("user",),
    public_url=lambda p: _profile_url(p.user),
    hint="Photo, bannière et présentation publiques des membres. Retire ici une photo inappropriée.",
))

register(Section(
    key="demandes-pro", label="Demandes pro", singular="demande pro", group="membres", icon="bolt",
    model=ProfessionalApplication,
    columns=[
        Column("user", "Membre", "user"),
        Column(lambda a: a.get_activity_display(), "Activité", "title"),
        Column("status", "Statut", "status"),
        Column("city", "Ville"),
        Column("created_at", "Envoyée", "datetime"),
    ],
    search=["user__username", "user__email", "structure_name", "city", "description"],
    filters=[Filter("status", "Statut"), Filter("activity", "Activité")],
    can_create=False, create_note="Les membres envoient leur demande depuis « Devenir pro ».",
    ordering=("-created_at",), related=("user", "reviewed_by"),
    actions=[
        Action("approuver", "Approuver", actions.approve_pro, icon="check", style="primary",
               when=lambda a: a.is_pending, message_label="Message de bienvenue (facultatif)"),
        Action("refuser", "Refuser", actions.reject_pro, icon="close", style="danger",
               when=lambda a: a.is_pending, message_label="Motif du refus (envoyé au membre)", message_required=True),
    ],
    page_url="pro:review_list",
    hint="Chaque activité professionnelle est validée à la main. Le membre reçoit un message de bienvenue, ou le motif du refus.",
))

register(Section(
    key="profils-coachs", label="Profils coachs", singular="profil coach", group="coachs", icon="stopwatch",
    model=CoachProfile,
    columns=[
        Column("user", "Coach", "user"),
        Column(lambda c: c.get_disciplines_display(), "Disciplines", "title"),
        Column("zone", "Zone"),
        Column("hourly_rate", "Tarif horaire de base", "money"),
        Column("is_active", "Actif", "bool"),
    ],
    search=["user__username", "zone", "city", "description"],
    filters=[Filter("discipline", "Discipline", choices=tuple(SPORTS), lookup=_coach_with_discipline), Filter("is_active", "Actif")],
    fields=["disciplines", "experience_years", "zone", "hourly_rate", "city", "phone", "description", "useful_links", "is_active"],
    form_class=CoachProfileStaffForm,
    can_create=False, create_note="Un profil coach naît de l'acceptation d'une demande pro.",
    date_field="validated_at", ordering=("-validated_at",), related=("user",),
    public_url=lambda c: _profile_url(c.user),
    hint="Fiches publiques des coachs validés. Désactiver un profil le retire de l'annuaire.",
))

register(Section(
    key="communautes", label="Communautés", singular="communauté", group="contenus", icon="users", model=Community,
    columns=[
        Column("name", "Nom", "title"),
        Column(lambda c: c.get_sport_display(), "Sport"),
        Column("visibility", "Accès", "status"),
        Column("creator", "Créée par", "user"),
        Column("is_active", "Active", "bool"),
        Column("created_at", "Création", "date"),
    ],
    search=["name", "description", "creator__username"],
    filters=[Filter("sport", "Sport"), Filter("visibility", "Accès"), Filter("is_active", "Active")],
    fields=["name", "description", "sport", "visibility", "creator", "photo", "banner", "is_active"],
    ordering=("-created_at",), related=("creator",),
    public_url=lambda c: c.get_absolute_url(),
    hint="Une communauté désactivée disparaît des listes ; ses membres et sa discussion restent.",
))


# --- Contenus et modération ----------------------------------------------------------------------

register(Section(
    key="signalements", label="Signalements", singular="signalement", group="contenus", icon="flag", model=Report,
    columns=[
        Column(lambda r: r.get_reason_display(), "Motif", "title"),
        Column("target_label", "Contenu signalé"),
        Column("reporter", "Par", "user"),
        Column("status", "Statut", "status"),
        Column("created_at", "Reçu", "datetime"),
    ],
    search=["target_label", "details", "reporter__username"],
    filters=[Filter("status", "Statut"), Filter("reason", "Motif")],
    can_create=False, create_note="Les membres signalent depuis le menu « … » des contenus.",
    ordering=("-created_at",), related=("reporter", "handled_by", "content_type"),
    actions=[
        Action("masquer", "Masquer le contenu", actions.report_hide, icon="eye-off", style="danger",
               when=actions.report_open, message_label="Note de modération (facultative)"),
        Action("classer", "Classer sans suite", actions.report_dismiss, icon="check",
               when=actions.report_open, message_label="Note de modération (facultative)"),
    ],
    hint="Masquer le contenu traite d'un coup tous les signalements ouverts sur lui. Chaque décision est historisée.",
))

register(Section(
    key="messages-contact", label="Messages de contact", singular="message de contact", group="contenus",
    icon="mail", model=ContactMessage,
    columns=[
        Column("name", "Nom", "title"),
        Column(lambda m: m.subject or _excerpt("message", 50)(m), "Objet"),
        Column("email", "E-mail"),
        Column("is_handled", "Traité", "bool"),
        Column("created_at", "Reçu", "datetime"),
    ],
    search=["name", "email", "subject", "message", "phone"],
    filters=[Filter("is_handled", "Traité")],
    fields=["is_handled"],
    can_create=False, create_note="Les messages arrivent du formulaire de contact du site.",
    ordering=("-created_at",), related=("user",),
    actions=[
        Action("traiter", "Marquer comme traité", actions.contact_handled, icon="check", style="primary",
               when=lambda m: not m.is_handled),
        Action("rouvrir", "Remettre à traiter", actions.contact_reopen, icon="refresh", when=lambda m: m.is_handled),
    ],
    hint="Réponds par e-mail ou par téléphone, puis marque le message comme traité.",
))

register(Section(
    key="publications", label="Publications", singular="publication", group="contenus", icon="grid", model=Post,
    columns=[
        Column(_excerpt("text"), "Texte", "title"),
        Column("author", "Auteur", "user"),
        Column("kind", "Type", "status"),
        Column("like_count", "J'aime", "number"),
        Column("is_hidden", "Masquée", "bool"),
        Column("created_at", "Publiée", "datetime"),
    ],
    search=["text", "author__username"],
    filters=[Filter("kind", "Type"), Filter("is_hidden", "Masquée"), Filter("is_share", "Partage")],
    fields=["text", "kind", "is_hidden"],
    create_fields=["author", "kind", "text"],
    ordering=("-created_at",), related=("author",),
    actions=[HIDE, SHOW],
    public_url=lambda p: p.get_absolute_url(),
    hint="Une publication masquée reste en base (pour l'historique) mais n'apparaît plus nulle part.",
))

register(Section(
    key="commentaires", label="Commentaires", singular="commentaire", group="contenus", icon="message", model=Comment,
    columns=[
        Column(_excerpt("text"), "Texte", "title"),
        Column("author", "Auteur", "user"),
        Column(lambda c: f"Publication n° {c.post_id}", "Sur"),
        Column("is_hidden", "Masqué", "bool"),
        Column("created_at", "Écrit", "datetime"),
    ],
    search=["text", "author__username"],
    filters=[Filter("is_hidden", "Masqué")],
    fields=["text", "is_hidden"],
    can_create=False, create_note="Les commentaires s'écrivent sous les publications.",
    ordering=("-created_at",), related=("author",),
    actions=[HIDE, SHOW],
    public_url=lambda c: c.post.get_absolute_url(),
))

register(Section(
    key="stories", label="Stories", singular="story", group="contenus", icon="play", model=Story,
    columns=[
        Column(lambda s: s.text or s.get_kind_display(), "Story", "title"),
        Column("author", "Auteur", "user"),
        Column("kind", "Type", "status"),
        Column("is_hidden", "Masquée", "bool"),
        Column("expires_at", "Fin à l'accueil", "datetime"),
    ],
    search=["text", "author__username"],
    filters=[Filter("kind", "Type"), Filter("is_hidden", "Masquée")],
    fields=["text", "is_hidden"],
    can_create=False, create_note="Les stories se publient depuis le bandeau de l'accueil (photo ou vidéo de 30 s).",
    ordering=("-created_at",), related=("author",),
    actions=[HIDE, SHOW],
))


# --- Activités -----------------------------------------------------------------------------------

register(Section(
    key="evenements", label="Événements", singular="événement", group="evenements", icon="trophy", model=SportEvent,
    columns=[
        Column("title", "Titre", "title"),
        Column("organizer", "Organisateur", "user"),
        Column("starts_at", "Début", "datetime"),
        Column("price", "Prix", "money"),
        Column("status", "Statut", "status"),
    ],
    search=["title", "city", "venue", "organizer__username"],
    filters=[Filter("status", "Statut"), Filter("sport", "Sport")],
    fields=["title", "sport", "city", "venue", "starts_at", "ends_at", "description", "capacity", "price", "cover", "status"],
    create_fields=["organizer", "title", "sport", "city", "venue", "starts_at", "ends_at", "description", "capacity", "price", "cover", "status"],
    ordering=("-starts_at",), date_field="starts_at", related=("organizer",),
    actions=[
        Action("annuler", "Annuler l'événement", actions.event_cancel, icon="close", style="danger",
               when=actions.event_open, message_label="Motif (envoyé aux inscrits)", message_required=True),
    ],
    public_url=lambda e: e.get_absolute_url(),
    hint="Annuler un événement prévient chaque inscrit et rembourse ceux qui ont payé.",
))

register(Section(
    key="espaces", label="Espaces", singular="espace", group="espaces", icon="map-pin", model=Facility,
    columns=[
        Column("name", "Nom", "title"),
        Column("manager", "Gestionnaire", "user"),
        Column("city", "Ville"),
        Column("hourly_price", "Prix / h", "money"),
        Column("status", "Statut", "status"),
    ],
    search=["name", "city", "address", "manager__username"],
    filters=[Filter("kind", "Type"), Filter("status", "Statut")],
    fields=["name", "kind", "description", "address", "city", "capacity", "equipment", "phone", "hourly_price",
            "opening_hour", "closing_hour", "cover", "status"],
    create_fields=["manager", "name", "kind", "description", "address", "city", "capacity", "equipment", "phone",
                   "hourly_price", "opening_hour", "closing_hour", "cover", "status"],
    ordering=("-created_at",), related=("manager",),
    public_url=lambda f: f.get_absolute_url(),
))

register(Section(
    key="reservations", label="Réservations", singular="réservation", group="espaces", icon="calendar", model=Booking,
    columns=[
        Column("facility", "Espace", "title"),
        Column("client", "Client", "user"),
        Column("start_at", "Créneau", "datetime"),
        Column("price", "Prix", "money"),
        Column("status", "Statut", "status"),
    ],
    search=["facility__name", "client__username", "note"],
    filters=[Filter("status", "Statut")],
    fields=["note", "manager_message"],
    can_create=False, create_note=PAID_FLOW,
    ordering=("-start_at",), date_field="start_at", related=("facility", "client"),
    hint="Les annulations et remboursements passent par le gestionnaire ou le client, avec la règle des 24 h.",
))

register(Section(
    key="cotisations", label="Cotisations d'équipe", singular="cotisation", group="espaces", icon="users",
    model=TeamCollection,
    columns=[
        Column("booking.facility", "Espace", "title"),
        Column("captain", "Capitaine", "user"),
        Column("total", "Total", "money"),
        Column("participants", "Joueurs", "number"),
        Column("deadline", "Date limite", "datetime"),
        Column("status", "Statut", "status"),
    ],
    search=["booking__facility__name", "captain__username", "token"],
    filters=[Filter("status", "Statut")],
    readonly=True, ordering=("-created_at",), related=("booking__facility", "captain"),
    public_url=lambda obj: obj.get_absolute_url(),
    hint="Chaque part est un paiement ordinaire (rubrique Paiements). Somme réunie : la réservation est réglée ; "
         "date limite dépassée ou annulation : chaque part est remboursée automatiquement.",
))

register(Section(
    key="offres", label="Offres", singular="offre", group="coachs", icon="tag", model=Offer,
    columns=[
        Column("title", "Offre", "title"),
        Column("owner", "Pro", "user"),
        Column("kind", "Type", "status"),
        Column("price", "Prix", "money"),
        Column("is_active", "Active", "bool"),
    ],
    search=["title", "description", "owner__username"],
    filters=[Filter("kind", "Type"), Filter("activity", "Métier"), Filter("is_active", "Active")],
    fields=["title", "description", "kind", "price", "sessions", "validity_days", "with_coach", "photo", "is_active"],
    create_fields=["owner", "activity", "kind", "facility", "title", "description", "price", "sessions",
                   "validity_days", "with_coach", "photo", "is_active"],
    ordering=("-created_at",), related=("owner",),
    public_url=lambda o: o.get_absolute_url(),
))

register(Section(
    key="souscriptions", label="Souscriptions", singular="souscription", group="coachs", icon="check", model=OfferPurchase,
    columns=[
        Column("title", "Offre", "title"),
        Column("member", "Membre", "user"),
        Column("price", "Prix", "money"),
        Column("sessions_remaining", "Séances restantes", "number"),
        Column("status", "Statut", "status"),
        Column("ends_at", "Fin", "date"),
    ],
    search=["title", "member__username", "offer__owner__username"],
    filters=[Filter("status", "Statut")],
    fields=["sessions_remaining", "ends_at"],
    can_create=False, create_note=PAID_FLOW,
    ordering=("-created_at",), related=("member", "offer"),
))


# --- Boutique ------------------------------------------------------------------------------------

register(Section(
    key="boutiques", label="Boutiques", singular="boutique", group="boutique", icon="cart", model=Shop,
    columns=[
        Column("name", "Boutique", "title"),
        Column("owner", "Vendeur", "user"),
        Column("city", "Ville"),
        Column("is_active", "Active", "bool"),
        Column("created_at", "Ouverture", "date"),
    ],
    search=["name", "city", "description", "owner__username"],
    filters=[Filter("is_active", "Active")],
    fields=["name", "description", "city", "phone", "is_active"],
    create_fields=["owner", "name", "slug", "description", "city", "phone", "is_active"],
    ordering=("-created_at",), related=("owner",),
    public_url=lambda s: s.get_absolute_url(),
))

register(Section(
    key="produits", label="Produits", singular="produit", group="boutique", icon="tag", model=Product,
    columns=[
        Column("name", "Produit", "title"),
        Column("shop", "Boutique"),
        Column("price", "Prix", "money"),
        Column("stock", "Stock", "number"),
        Column("is_visible", "En vente", "bool"),
    ],
    search=["name", "description", "shop__name", "category__name"],
    filters=[Filter("condition", "État"), Filter("is_visible", "En vente")],
    fields=["name", "category", "category_other", "condition", "description", "price", "stock", "photo", "is_visible"],
    create_fields=["shop", "name", "category", "category_other", "condition", "description", "price", "stock", "photo", "is_visible"],
    ordering=("-created_at",), related=("shop", "category"),
    public_url=lambda p: p.get_absolute_url(),
))

register(Section(
    key="categories", label="Catégories", singular="catégorie", group="boutique", icon="grid", model=Category,
    columns=[
        Column("name", "Catégorie", "title"),
        Column("slug", "Adresse", "code"),
        Column("position", "Ordre", "number"),
        Column("is_other", "« Autre »", "bool"),
    ],
    search=["name", "slug"],
    filters=[Filter("is_other", "« Autre »")],
    fields=["name", "slug", "position", "is_other"],
    date_field="", ordering=("position", "name"),
    hint="Une catégorie « Autre » demande au vendeur de préciser. Une catégorie utilisée par des produits ne se supprime pas.",
))

register(Section(
    key="commandes", label="Commandes", singular="commande", group="boutique", icon="cart", model=Order,
    columns=[
        Column("reference", "Référence", "title"),
        Column("buyer", "Acheteur", "user"),
        Column("shop", "Boutique"),
        Column("total", "Total", "money"),
        Column("status", "Statut", "status"),
        Column("created_at", "Passée", "datetime"),
    ],
    search=["reference", "buyer__username", "shop__name", "city"],
    filters=[Filter("status", "Statut")],
    fields=["tracking_note", "address", "city", "phone"],
    can_create=False, create_note=PAID_FLOW,
    ordering=("-created_at",), related=("buyer", "shop"),
    public_url=lambda o: o.get_absolute_url(),
))


# --- Argent (lecture seule pour ce qui touche aux paiements) -------------------------------------

register(Section(
    key="paiements", label="Paiements", singular="paiement", group="argent", icon="shield", model=Payment,
    columns=[
        Column("reference", "Référence", "title"),
        Column("payer", "Payeur", "user"),
        Column("purpose", "Objet", "status"),
        Column("amount", "Montant", "money"),
        Column("method", "Moyen", "status"),
        Column("status", "Statut", "status"),
        Column("created_at", "Date", "datetime"),
    ],
    search=["reference", "description", "payer__username", "beneficiary__username"],
    filters=[Filter("status", "Statut"), Filter("purpose", "Objet"), Filter("method", "Moyen")],
    readonly=True, ordering=("-created_at",), related=("payer", "beneficiary"),
    hint="Tous les paiements simulés. Lecture seule : un paiement ne se modifie ni ne se supprime.",
))

register(Section(
    key="grand-livre", label="Grand livre", singular="écriture", group="argent", icon="file", model=LedgerEntry,
    columns=[
        Column("payment.reference", "Paiement", "title"),
        Column("beneficiary", "Pro", "user"),
        Column("gross", "Brut", "money"),
        Column("commission", "Commission", "money"),
        Column("net", "Net", "money"),
        Column("franchise_applied", "Offert", "bool"),
        Column("created_at", "Date", "datetime"),
    ],
    search=["payment__reference", "beneficiary__username", "activity"],
    filters=[Filter("kind", "Type"), Filter("franchise_applied", "Démarrage offert")],
    readonly=True, ordering=("-created_at",), related=("payment", "beneficiary"),
    hint="Une écriture par paiement réussi : brut, commission MITRUN et net reversé au pro.",
))

register(Section(
    key="boosters", label="Booster", singular="Booster", group="argent", icon="bolt", model=BoostSubscription,
    columns=[
        Column("user", "Pro", "user"),
        Column("starts_at", "Début", "date"),
        Column("ends_at", "Fin", "date"),
        Column("is_cancelled", "Arrêté", "bool"),
    ],
    search=["user__username", "payment__reference"],
    filters=[Filter("is_cancelled", "Arrêté")],
    fields=["ends_at", "is_cancelled"],
    can_create=False, create_note=PAID_FLOW,
    ordering=("-starts_at",), related=("user", "payment"),
    actions=[Action("arreter", "Arrêter le Booster", actions.booster_stop, icon="close", style="danger",
                    when=actions.booster_running, message_label="Motif (interne)")],
))

register(Section(
    key="badges-verifie", label="Badges Vérifié", singular="badge Vérifié", group="argent", icon="verified",
    model=VerificationRequest,
    columns=[
        Column("user", "Pro", "user"),
        Column("status", "Statut", "status"),
        Column("paid_at", "Payé", "datetime"),
        Column("ends_at", "Fin", "date"),
    ],
    search=["user__username", "decision_message"],
    filters=[Filter("status", "Statut")],
    can_create=False, create_note=PAID_FLOW,
    ordering=("-created_at",), related=("user", "reviewed_by", "payment"),
    actions=[
        Action("accorder", "Accorder le badge", actions.approve_badge, icon="verified", style="primary",
               when=actions.badge_pending, message_label="Message au pro (facultatif)"),
        Action("refuser", "Refuser et rembourser", actions.reject_badge, icon="close", style="danger",
               when=actions.badge_pending, message_label="Motif du refus (envoyé au pro)", message_required=True),
    ],
    hint="File des certifications : contrôle le profil, puis accorde le badge ou refuse (remboursement automatique).",
))

register(Section(
    key="parrainages", label="Parrainages", singular="parrainage", group="argent", icon="gift", model=ReferralReward,
    columns=[
        Column("sponsor", "Parrain", "user"),
        Column("referee", "Filleul", "user"),
        Column("amount", "Récompense", "money"),
        Column("status", "Statut", "status"),
        Column("payout_reference", "Versement", "code"),
        Column("created_at", "Créée", "date"),
    ],
    search=["sponsor__username", "referee__username", "payout_reference", "payout_phone"],
    filters=[Filter("status", "Statut"), Filter("payout_method", "Moyen")],
    fields=["refusal_reason"],
    can_create=False, create_note="Une récompense naît de la première transaction réussie d'un filleul.",
    ordering=("-created_at",), related=("sponsor", "referee"),
    hint="Les versements sont vérifiés automatiquement (filleul actif, transaction ni annulée ni remboursée).",
))

register(Section(
    key="recus", label="Reçus", singular="reçu", group="argent", icon="file", model=Receipt,
    columns=[
        Column("number", "Numéro", "title"),
        Column("object_label", "Objet"),
        Column("amount", "Montant", "money"),
        Column("method_label", "Moyen"),
        Column("issued_at", "Émis", "datetime"),
    ],
    search=["number", "object_label", "payment__reference", "payment__payer__username"],
    readonly=True, date_field="issued_at", ordering=("-issued_at",), related=("payment",),
    public_url=lambda r: reverse("finance:receipt_detail", args=[r.number]),
    hint="Reçus numérotés MIT-AAAA-000123. Lecture seule.",
))


# --- Site ----------------------------------------------------------------------------------------

register(Section(
    key="bannieres", label="Bannières des pages", singular="bannière", group="medias", icon="image", model=SiteBanner,
    columns=[
        Column(lambda b: b.get_page_display(), "Page", "title"),
        Column("image", "Image", "image"),
        Column("title", "Titre"),
        Column("is_active", "Active", "bool"),
        Column("updated_at", "Modifiée", "date"),
    ],
    search=["title", "text"],
    filters=[Filter("page", "Page"), Filter("is_active", "Active")],
    fields=["page", "image", "title", "text", "is_active"],
    date_field="updated_at", ordering=("page",),
    hint="Image panoramique (3:1) en tête des pages Coachs, Espaces, Boutique, Communautés, Événements et Publications.",
))

register(Section(
    key="visuels", label="Médiathèque · toutes les images", singular="visuel", group="medias", icon="image", model=SiteAsset,
    columns=[
        Column(lambda a: a.get_key_display(), "Emplacement", "title"),
        Column("file", "Fichier", "image"),
        Column("alt", "Texte alternatif"),
        Column("updated_at", "Modifié", "date"),
    ],
    search=["alt"],
    # Tout passe par la médiathèque (page dédiée) : historique des versions, original et mode d'affichage.
    fields=[], can_create=False, can_delete=False,
    create_note="Les visuels se remplacent dans la médiathèque « Visuels du site » : l'ancien fichier reste dans l'historique.",
    file_kinds={"file": "image"},
    date_field="updated_at", ordering=("key",),
    page_url="backoffice:visuals",
    hint="Toutes les images du site, classées par page : logo, bannières, visuels de l'accueil, images par défaut des contenus.",
))

register(Section(
    key="a-la-une", label="À la une", singular="élément à la une", group="medias", icon="star", model=FeaturedItem,
    columns=[
        Column("title", "Titre", "title"),
        Column("image", "Image", "image"),
        Column("position", "Ordre", "number"),
        Column("is_active", "Actif", "bool"),
        Column("ends_at", "Jusqu'au", "date"),
    ],
    search=["title", "label", "text"],
    filters=[Filter("is_active", "Actif")],
    fields=["label", "title", "text", "image", "url", "position", "is_active", "starts_at", "ends_at"],
    ordering=("position", "-created_at"),
    hint="Sélection de l'équipe affichée sur l'accueil. Lien interne au site uniquement (ex. /evenements/).",
))

register(Section(
    key="auteurs", label="Auteurs (Découvrir Mitrun)", singular="auteur", group="medias", icon="users", model=AboutAuthor,
    columns=[
        Column("full_name", "Nom", "title"),
        Column("photo", "Photo", "image"),
        Column("role", "Rôle"),
        Column("position", "Ordre", "number"),
        Column("is_active", "Affiché", "bool"),
    ],
    search=["first_name", "last_name", "role", "bio"],
    filters=[Filter("is_active", "Affiché")],
    fields=["first_name", "last_name", "role", "bio", "photo", "position", "is_active"],
    ordering=("position", "id"),
    public_url=lambda a: reverse("core:about") + "#authors-title",
    hint="Cartes de la section « Les auteurs » de la page Découvrir Mitrun : portrait, nom, rôle et courte présentation. "
         "Les photos s'affichent en noir et blanc par défaut ; tant qu'aucune carte n'existe, la liste en texte des paramètres est utilisée.",
))

HOME_SOURCES = {
    "manual": ("verified", "Choisi par l'équipe"),
    "boosted": ("booked", "Organisateur Boosté"),
    "upcoming": ("neutral", "Le plus proche"),
}


def _home_events_panel():
    """Les cartes affichées en ce moment sur l'accueil, avec la raison de leur présence."""
    from apps.events.services import home_events

    events = home_events()
    if not events:
        return mark_safe(
            '<div class="card card--surface bo-panel"><p class="bo-panel__title">Sur l’accueil maintenant</p>'
            '<p class="muted">Aucun événement publié à venir : la section n’affiche pas de cartes.</p></div>'
        )
    items = format_html_join(
        "",
        '<li><span class="bo-panel__rank">{}</span><a href="{}">{}</a> <span class="muted">· {}</span> '
        '<span class="badge badge--{}">{}</span></li>',
        (
            (
                index,
                event.get_absolute_url(),
                event.title,
                timezone.localtime(event.starts_at).strftime("%d/%m/%Y %H:%M"),
                *HOME_SOURCES[event.home_source],
            )
            for index, event in enumerate(events, start=1)
        ),
    )
    return format_html(
        '<div class="card card--surface bo-panel"><p class="bo-panel__title">Sur l’accueil maintenant ({} / {})</p>'
        '<ol class="bo-panel__list" role="list">{}</ol></div>',
        len(events),
        FeaturedEvent.SLOTS,
        items,
    )


def _feature_state(queryset, raw):
    now = timezone.now()
    open_event = Q(
        event__status=SportEvent.Status.PUBLISHED, event__starts_at__gt=now, event__organizer__is_active=True
    )
    if raw == FeaturedEvent.State.EXPIRED:
        return queryset.filter(ends_at__lte=now)
    if raw == FeaturedEvent.State.UNAVAILABLE:
        return queryset.filter(ends_at__gt=now).exclude(open_event)
    if raw == FeaturedEvent.State.SCHEDULED:
        return queryset.filter(open_event, starts_at__gt=now)
    return queryset.running(now).filter(open_event)


register(Section(
    key="evenements-accueil", label="Événements à l'accueil", singular="mise en avant d'événement", group="evenements",
    icon="trophy", model=FeaturedEvent,
    columns=[
        Column("event.title", "Événement", "title"),
        Column("position", "Priorité", "number"),
        Column("starts_at", "Début d'affichage", "datetime"),
        Column("ends_at", "Fin d'affichage", "datetime"),
        Column(lambda f: f.get_state_display(), "État"),
        Column("added_by", "Ajouté par", "user"),
    ],
    search=["event__title", "event__city", "event__organizer__username"],
    filters=[Filter("etat", "État", choices=tuple(FeaturedEvent.State.choices), lookup=_feature_state)],
    fields=["event", "position", "starts_at", "duration", "ends_at"],
    form_class=FeaturedEventForm,
    ordering=("-ends_at", "position"), date_field="starts_at", related=("event", "event__organizer", "added_by"),
    public_url=lambda f: f.event.get_absolute_url(),
    panel=_home_events_panel,
    detail_fields=["event", "position", "starts_at", "ends_at", "added_by", "created_at"],
    hint="4 cartes au plus sur l'accueil : d'abord les événements choisis ici pendant leur période d'affichage (par priorité), "
         "puis ceux des organisateurs Boostés, puis les plus proches. Supprimer une mise en avant la retire de l'accueil.",
))

register(Section(
    key="journal", label="Journal d'audit", singular="entrée du journal", group="rapports", icon="list", model=AuditLog,
    columns=[
        Column(lambda e: e.get_action_display(), "Action", "title"),
        Column("actor", "Auteur", "user"),
        Column("target_repr", "Cible"),
        Column("message", "Détail"),
        Column("ip_address", "Adresse IP", "code"),
        Column("created_at", "Date", "datetime"),
    ],
    search=["target_repr", "message", "actor__username", "target_type", "ip_address"],
    filters=[Filter("action", "Action")],
    readonly=True, ordering=("-created_at", "-id"), related=("actor",),
    hint="Connexions, échecs, changements de compte, validations, paiements et actions du back-office. Lecture seule.",
))
