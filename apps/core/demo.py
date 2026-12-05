"""
Données de démonstration de MITRUN (cahier des charges 17.2).

Tout passe par les services du site : demandes pro validées par l'équipe,
paiements simulés réglés (reçus, grand livre, commission, parrainage,
notifications), réservations confirmées, commandes expédiées, publications,
stories, communautés, discussions, signalement et message de contact.
Les photos viennent de static/img/photos (licence Unsplash).

Utilisation : python manage.py mitrun_demo (voir la commande pour les options).
"""

from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.bookings import services as bookings
from apps.communities import services as communities
from apps.communities.models import Community
from apps.core.images import normalize_image
from apps.core.models import ContactMessage, FeaturedItem
from apps.events import services as events
from apps.events.models import SportEvent
from apps.facilities.models import Facility
from apps.finance import options
from apps.finance.models import PlatformSettings, ProClick, VerificationRequest
from apps.marketplace import services as shop_services
from apps.marketplace.models import Category, Product, Shop
from apps.messaging import services as messaging
from apps.offers import services as offers
from apps.offers.models import Offer
from apps.payments.services import choose_method, complete_payment
from apps.posts import services as posts
from apps.posts.models import Post, Story
from apps.professional_profiles.models import ProfessionalApplication
from apps.professional_profiles.services import approve_application, submit_application
from apps.profiles.models import Follow
from apps.reports.services import file_report
from apps.reviews.models import Review
from apps.reviews.services import save_review

User = get_user_model()

TEAM_USERNAME = "equipe"
DEFAULT_PASSWORD = "Mitrun!Demo2026"
PHOTOS = Path(settings.BASE_DIR) / "static" / "img" / "photos"


class DemoError(Exception):
    pass


@dataclass
class Report:
    created: dict = field(default_factory=dict)

    def add(self, label: str, count: int = 1):
        self.created[label] = self.created.get(label, 0) + count


# --- Photos -------------------------------------------------------------------------------------


def photo(name: str, *, width: int, ratio: float | None = None) -> ContentFile:
    with open(PHOTOS / name, "rb") as handle:
        return normalize_image(ContentFile(handle.read(), name=name), max_width=width, ratio=ratio)


def raw_photo(name: str) -> ContentFile:
    with open(PHOTOS / name, "rb") as handle:
        return ContentFile(handle.read(), name=name)


# --- Événements à venir de l'accueil -------------------------------------------------------------

# Quatre événements publiés, étalés sur un mois : la section « Événements » de l'accueil
# garde ses quatre cartes empilées pendant des semaines après le chargement de la démo.
HOME_EVENTS = [
    ("Marche santé de Bonapriso", "athletisme", "Esplanade de Bonapriso", 4, 7, 0, 150, "communaute.jpg",
     "Cinq kilomètres de marche rapide en groupe, encadrés par un coach. Ouvert à tous, eau offerte à l'arrivée."),
    ("Tournoi de basket 3x3", "basketball", "Playground d'Akwa", 10, 16, 3000, 48, "evenement.jpg",
     "Seize équipes de trois, matchs de dix minutes, finale en nocturne. Inscription par équipe ou en solo."),
    ("Initiation à la boxe éducative", "boxe", "Salle Ring 237, Makepe", 17, 10, 2500, 20, "pompes.jpg",
     "Deux heures pour découvrir la boxe sans contact : déplacements, garde, enchaînements. Gants fournis."),
    ("Sortie vélo vers Japoma", "cyclisme", "Départ du rond-point de Ndokoti", 24, 6, 1500, 60, "piste.jpg",
     "Quarante kilomètres aller-retour à allure régulière, voiture d'assistance et pause fruits à mi-parcours."),
]


def add_home_events(organizer, report: Report | None = None) -> int:
    """Crée les événements de HOME_EVENTS qui n'existent pas encore (sans doublon si relancé)."""
    created = 0
    for title, sport, venue, starts_in, hour, price, capacity, picture, description in HOME_EVENTS:
        if SportEvent.objects.filter(organizer=organizer, title=title).exists():
            continue
        start = (timezone.localtime() + timedelta(days=starts_in)).replace(hour=hour, minute=0, second=0, microsecond=0)
        item = SportEvent(organizer=organizer, title=title, sport=sport, city="Douala", venue=venue, price=price,
                          capacity=capacity, starts_at=start, ends_at=start + timedelta(hours=3),
                          description=description, status=SportEvent.Status.PUBLISHED)
        item.cover.save("couverture.jpg", photo(picture, width=1600, ratio=1.6), save=False)
        item.save()
        created += 1
    if report and created:
        report.add("événements", created)
    return created


# --- Paiement simulé ----------------------------------------------------------------------------


def pay(payment, method: str = "mtn", phone: str = "657318872"):
    choose_method(payment, method, phone)
    return complete_payment(payment, "success")


# --- Membres ------------------------------------------------------------------------------------

MEMBERS = [
    # pseudo, prénom, nom, ville, photo, bannière, bio, parrain
    ("arsene237", "Arsène", "Goudjo", "Douala", "footballeur.jpg", "piste.jpg",
     "Semi-marathonien du dimanche, footballeur le jeudi soir.", None),
    ("awa_ngono", "Awa", "Ngono", "Yaoundé", "athlete.jpg", "communaute.jpg",
     "Fitness, course à pied et beaucoup de motivation.", None),
    ("brice_fotso", "Brice", "Fotso", "Douala", "pompes.jpg", "espace.jpg",
     "Je reprends le sport : objectif 10 km avant juin.", "arsene237"),
    ("linda_mbarga", "Linda", "Mbarga", "Bafoussam", "coach.jpg", "evenement.jpg",
     "Ancienne basketteuse, je veux transmettre.", None),
    ("coach_paul", "Paul", "Ekambi", "Douala", "coach.jpg", "piste.jpg",
     "Coach running et préparation physique. Diplômé d'État, 9 ans d'expérience.", None),
    ("coach_mireille", "Mireille", "Etoa", "Yaoundé", "pompes.jpg", "athlete.jpg",
     "Coach fitness : renforcement, cardio, remise en forme.", None),
    ("five_arena", "Five", "Arena", "Douala", "espace.jpg", "footballeur.jpg",
     "Terrains de foot à 5 couverts et éclairés à Bonamoussadi.", None),
    ("kmer_sport", "Kmer", "Sport", "Douala", "boutique.jpg", "boutique.jpg",
     "Équipement de running et de football, neuf et d'occasion.", None),
    ("douala_running", "Douala", "Running Club", "Douala", "evenement.jpg", "athlete.jpg",
     "Courses populaires et sorties collectives à Douala.", None),
]

APPLICATIONS = [
    ("coach_paul", {"activity": "coach", "disciplines": ["running", "athletisme"], "experience_years": 9, "zone": "Bonapriso, Akwa, Bonanjo",
                    "hourly_rate": 5000, "description": "Préparation 10 km, semi et marathon. Séances au stade Omnisports et au bord du Wouri."}),
    ("coach_mireille", {"activity": "coach", "disciplines": ["fitness", "crossfit", "yoga"], "experience_years": 6, "zone": "Bastos, Mvog-Mbi",
                        "hourly_rate": 4000, "description": "Renforcement musculaire et cardio, en salle ou en plein air, seule ou en petit groupe."}),
    ("five_arena", {"activity": "facility_manager", "structure_name": "Five Arena Bonamoussadi",
                    "description": "Deux terrains de five couverts, vestiaires et parking."}),
    ("kmer_sport", {"activity": "seller", "structure_name": "Kmer Sport Équipement",
                    "description": "Boutique d'équipement sportif, livraison à Douala sous 48 h."}),
    ("douala_running", {"activity": "organizer", "structure_name": "Douala Running Club",
                        "description": "Association qui organise des courses populaires depuis 2019."}),
]


def make_member(report, username, first, last, city, avatar, banner, bio, sponsor, password):
    member = User(
        username=username,
        email=f"{username}@demo.mitrun.cm",
        first_name=first,
        last_name=last,
        terms_accepted_at=timezone.now(),
        terms_version=settings.MITRUN_TERMS_VERSION,
        referred_by=User.objects.filter(username=sponsor).first() if sponsor else None,
    )
    member.set_password(password)
    member.save()
    profile = member.profile
    profile.display_name = f"{first} {last}".strip()
    profile.city = city
    profile.bio = bio
    profile.avatar.save("avatar.jpg", photo(avatar, width=640, ratio=1.0), save=False)
    profile.banner.save("banniere.jpg", photo(banner, width=1800, ratio=3.0), save=False)
    profile.save()
    report.add("membres")
    return member


def apply_pro(member, values, *, city: str, phone: str) -> ProfessionalApplication:
    application = ProfessionalApplication(
        user=member,
        city=city,
        phone=phone,
        useful_links=f"https://instagram.com/{member.username}",
        accepted_pro_terms_at=timezone.now(),
        pro_terms_version=settings.MITRUN_PRO_TERMS_VERSION,
        **values,
    )
    return submit_application(application)


# --- Chargement complet -------------------------------------------------------------------------


def load(password: str = DEFAULT_PASSWORD) -> Report:
    """Charge toutes les données. À appeler dans une transaction (voir la commande)."""
    if User.objects.filter(username=TEAM_USERNAME).exists():
        raise DemoError("Les données de démonstration sont déjà chargées (le compte « equipe » existe).")
    report = Report()
    now = timezone.now()

    # Équipe MITRUN.
    team = User(
        username=TEAM_USERNAME, email="equipe@demo.mitrun.cm", first_name="Équipe", last_name="MITRUN",
        is_staff=True, is_superuser=True, terms_accepted_at=now, terms_version=settings.MITRUN_TERMS_VERSION,
    )
    team.set_password(password)
    team.save()
    team.profile.display_name = "Équipe MITRUN"
    team.profile.save()
    report.add("membres")

    users = {}
    for row in MEMBERS:
        users[row[0]] = make_member(report, *row, password)

    # Demandes pro : envoyées par les membres, validées par l'équipe.
    phones = iter(["657 31 88 72", "699 12 34 56", "677 45 67 89", "655 98 76 54", "690 11 22 33"])
    for username, values in APPLICATIONS:
        member = users[username]
        application = apply_pro(member, dict(values), city=member.profile.city, phone=next(phones))
        approve_application(application, team)
        report.add("activités pro validées")
    for username, role in (("coach_paul", "coach"), ("coach_mireille", "coach"), ("five_arena", "facility_manager"),
                           ("kmer_sport", "seller"), ("douala_running", "organizer")):
        User.objects.filter(pk=users[username].pk).update(role=role)
        users[username].refresh_from_db()
    apply_pro(users["linda_mbarga"], {"activity": "coach", "discipline": "basketball", "experience_years": 4,
                                      "zone": "Bafoussam centre", "hourly_rate": 3500,
                                      "description": "Ancienne joueuse de Nationale 1, j'entraîne les jeunes du quartier."},
              city="Bafoussam", phone="694 55 66 77")
    report.add("demande pro en attente")

    paul, mireille, arena, kmer, club = (users[name] for name in ("coach_paul", "coach_mireille", "five_arena", "kmer_sport", "douala_running"))
    arsene, awa, brice, linda = (users[name] for name in ("arsene237", "awa_ngono", "brice_fotso", "linda_mbarga"))

    # Espaces sportifs.
    five_a = Facility(
        manager=arena, name="Five Arena Bonamoussadi", kind="five", city="Douala", address="Carrefour Bonamoussadi",
        description="Terrain de foot à 5 couvert, gazon synthétique récent, éclairage LED. Vestiaires et douches.",
        capacity=10, equipment="Ballons, chasubles, vestiaires, douches, parking", phone="677 45 67 89",
        hourly_price=15000, opening_hour=8, closing_hour=23, status=Facility.Status.PUBLISHED,
    )
    five_a.cover.save("espace.jpg", photo("espace.jpg", width=1600, ratio=1.6), save=False)
    five_a.save()
    gym = Facility(
        manager=arena, name="Arena Fitness Club", kind="gym", city="Douala", address="Rue des Écoles, Bonamoussadi",
        description="Salle de musculation et de cardio, cours collectifs le soir.", capacity=40,
        equipment="Tapis, vélos, haltères, machines guidées", phone="677 45 67 89", hourly_price=3000,
        opening_hour=6, closing_hour=22, status=Facility.Status.PUBLISHED,
    )
    gym.cover.save("salle.jpg", photo("pompes.jpg", width=1600, ratio=1.6), save=False)
    gym.save()
    report.add("espaces", 2)

    # Offres.
    def offer(owner, activity, kind, title, price, description, picture, *, sessions=None, facility=None, validity=60, with_coach=False):
        item = Offer(owner=owner, activity=activity, kind=kind, title=title, price=price, description=description,
                     sessions=sessions, facility=facility, validity_days=validity, with_coach=with_coach)
        item.photo.save("offre.jpg", photo(picture, width=Offer.PHOTO_WIDTH, ratio=Offer.PHOTO_RATIO), save=False)
        item.save()
        report.add("offres")
        return item

    pack = offer(paul, "coach", "session_pack", "Prépa semi-marathon · 10 séances", 40000,
                 "Dix séances de 1 h 30 : fractionné, sortie longue, gainage. Plan personnalisé fourni.", "piste.jpg", sessions=10)
    offer(paul, "coach", "monthly", "Running club · accès au mois", 15000,
          "Trois sorties encadrées par semaine, tous niveaux.", "athlete.jpg", validity=30)
    offer(mireille, "coach", "session_pack", "Remise en forme · 8 séances", 28000,
          "Renforcement et cardio, programme adapté à ton niveau.", "pompes.jpg", sessions=8)
    offer(arena, "facility_manager", "package", "Carte 5 matchs de five", 65000,
          "Cinq créneaux d'une heure, ballons et chasubles fournis.", "footballeur.jpg", sessions=5, facility=five_a)

    # Boutique.
    shop = Shop.objects.create(
        owner=kmer, name="Kmer Sport Équipement", city="Douala", phone="655 98 76 54",
        description="Équipement de running et de football, neuf et d'occasion. Livraison à Douala sous 48 h.",
    )
    products = []
    for name, slug, condition, price, stock, picture in (
        ("Chaussures de running Volt 42", "chaussures-de-running", "new", 38000, 6, "boutique.jpg"),
        ("Ballon de football taille 5", "ballons-de-football", "new", 12500, 14, "footballeur.jpg"),
        ("Maillot d'entraînement respirant", "maillots", "like_new", 9000, 3, "athlete.jpg"),
        ("Tapis de sol fitness 10 mm", "yoga-et-tapis-de-sol", "good", 7500, 0, "pompes.jpg"),
        ("Pointes d'athlétisme sprint", "athletisme", "refurbished", 21000, 2, "piste.jpg"),
        ("Sac de sport 40 L", "sacs-de-sport", "new", 15000, 8, "coach.jpg"),
        ("Gourde isotherme 750 ml", "boissons-et-gourdes", "new", 6500, 20, "evenement.jpg"),
    ):
        category = Category.objects.filter(slug=slug).first() or Category.objects.filter(is_other=False).first()
        product = Product(shop=shop, name=name, category=category, condition=condition, price=price, stock=stock,
                          description=f"{name}. Article contrôlé avant expédition, photos réelles.")
        product.photo.save("produit.jpg", photo(picture, width=900, ratio=1.0), save=False)
        product.save()
        products.append(product)
    report.add("produits", len(products))

    # Événements.
    def event(title, sport, venue, starts_in, hour, price, capacity, picture, description, status="published"):
        start = (timezone.localtime() + timedelta(days=starts_in)).replace(hour=hour, minute=0, second=0, microsecond=0)
        item = SportEvent(organizer=club, title=title, sport=sport, city="Douala", venue=venue, price=price,
                          capacity=capacity, starts_at=start, ends_at=start + timedelta(hours=3),
                          description=description, status=status)
        item.cover.save("couverture.jpg", photo(picture, width=1600, ratio=1.6), save=False)
        item.save()
        report.add("événements")
        return item

    footing = event("Footing du matin au bord du Wouri", "running", "Rond-point Deïdo", 1, 6, 0, 25, "piste.jpg",
                    "Sortie collective de 8 km, allure tranquille. Échauffement à 6 h 15.")
    semi = event("Semi-marathon de Douala", "running", "Stade de la Réunification", 6, 6, 5000, 200, "athlete.jpg",
                 "21,1 km à travers Bonanjo et Akwa. Dossard, ravitaillements et médaille à l'arrivée.")
    event("Tournoi de five du samedi", "football", "Five Arena, Bonamoussadi", 3, 15, 2000, 40, "footballeur.jpg",
          "Tournoi à 8 équipes de 5. Inscription individuelle, équipes tirées au sort sur place.")
    event("Stage de natation pour débutants", "natation", "Piscine du Bois des Singes", 14, 9, 15000, 12, "espace.jpg",
          "Trois matinées pour apprendre à nager sereinement.", status="draft")
    add_home_events(club, report)

    # Paiements de bout en bout (reçus, grand livre, commission, parrainage, notifications).
    pay(offers.start_subscription(pack, brice).payment)  # filleul d'Arsène : récompense de parrainage
    report.add("souscriptions")
    pay(offers.start_subscription(pack, awa).payment, "orange", "699123456")
    report.add("souscriptions")

    for product in products[:2]:
        shop_services.add_to_cart(arsene, product, 1)
    order = shop_services.place_order(
        buyer=arsene, shop=shop, lines=[(product, 1) for product in products[:2]],
        address="Rue Njo-Njo, Bonapriso", city="Douala", phone="657318872", from_cart=True,
    )
    pay(order.payment, "card", "")
    order.refresh_from_db()
    shop_services.ship(order, kmer, "Livraison par moto demain matin.")
    report.add("commandes")

    day = timezone.localdate() + timedelta(days=2)
    booking = bookings.create_booking(five_a, awa, day, 18, 2, note="Match entre collègues")
    pay(booking.payment)
    booking.refresh_from_db()
    bookings.confirm_booking(booking, arena, "Terrain n° 1, vestiaires ouverts dès 17 h 45.")
    report.add("réservations")

    events.register(footing, arsene)
    registration = events.register(semi, arsene)
    if registration.payment_id:
        pay(registration.payment, "card", "")
    events.register(semi, awa)  # inscription en attente de paiement
    report.add("inscriptions aux événements", 3)

    pay(options.start_booster_purchase(paul))
    report.add("Booster")
    pay(options.start_verification_request(paul), "orange", "699123456")
    options.approve_verification(VerificationRequest.objects.get(user=paul, status=VerificationRequest.Status.PENDING), team)
    pay(options.start_verification_request(mireille))  # reste dans la file des certifications
    report.add("badges Vérifié", 2)

    # Visites uniques du profil de Paul (démarrage offert dépassé : la commission s'applique).
    for index in range(12):
        ProClick.objects.get_or_create(kind=ProClick.Kind.COACH, target_id=paul.pk, owner=paul, visitor_key=f"demo-{index}")

    # Avis.
    save_review(author=brice, pro=paul, target_type=Review.Target.COACH, target_id=paul.pk, rating=5,
                comment="Plan clair, séances exigeantes mais adaptées. Je recommande.")
    save_review(author=awa, pro=arena, target_type=Review.Target.FACILITY, target_id=five_a.pk, rating=4,
                comment="Terrain propre et bien éclairé, vestiaires corrects.")
    report.add("avis", 2)

    # Réseau social.
    for follower, following in ((arsene, paul), (awa, paul), (brice, paul), (arsene, club), (awa, mireille), (linda, arsene)):
        Follow.objects.get_or_create(follower=follower, following=following)
    p1 = posts.create_post(
        author=paul,
        text="Séance de fractionné ce matin au stade Omnisports : 10 × 400 m, récupération 1 min. Qui vient samedi ? @arsene237",
        media=[(raw_photo("piste.jpg"), "image"), (raw_photo("athlete.jpg"), "image")],
    )
    posts.create_post(author=paul, text="Nouvelle prépa semi-marathon : 10 séances, plan personnalisé.",
                      kind=Post.Kind.OFFER, link=f"offer:{pack.pk}", media=[(raw_photo("coach.jpg"), "image")])
    posts.create_post(author=kmer, text="Arrivage : les Volt 42, parfaites pour le bitume de Douala.",
                      kind=Post.Kind.OFFER, link=f"product:{products[0].pk}", media=[(raw_photo("boutique.jpg"), "image")])
    p4 = posts.create_post(author=arsene, text="Premier 15 km bouclé en 1 h 18. Merci coach pour la prépa !",
                           media=[(raw_photo("footballeur.jpg"), "image")])
    spam = posts.create_post(author=linda, text="Gagne 500 000 XAF en une semaine, écris-moi en privé !!!")
    posts.share_post(p1, arsene, "Rejoignez-nous samedi !")
    root = posts.add_comment(post=p1, author=arsene, text="Présent samedi, on part à quelle heure ?")
    posts.add_comment(post=p1, author=paul, text="6 h 30 devant l'entrée principale.", reply_to=root)
    posts.add_comment(post=p4, author=awa, text="Bravo, belle progression !")
    posts.toggle_like(p1, arsene)
    posts.toggle_like(p1, awa)
    posts.toggle_like(p4, paul)
    posts.create_story(author=paul, kind=Story.Kind.TEXT, text="Séance gratuite samedi 6 h 30 au stade !",
                       background=Story.Background.SUNSET)
    posts.create_story(author=paul, kind=Story.Kind.PHOTO, upload=raw_photo("pompes.jpg"))
    posts.create_story(author=awa, kind=Story.Kind.TEXT, text="Objectif 10 km en 55 min 💪", background=Story.Background.GREEN)
    report.add("publications", 6)
    report.add("stories", 3)

    # Communautés et discussions.
    def community(creator, name, sport, visibility, picture, banner, description):
        item = Community(name=name, sport=sport, visibility=visibility, description=description)
        item.photo.save("photo.jpg", photo(picture, width=640, ratio=1.0), save=False)
        item.banner.save("banniere.jpg", photo(banner, width=1800, ratio=3.0), save=False)
        report.add("communautés")
        return communities.create_community(creator=creator, community=item)

    runners = community(paul, "Runners de Bonamoussadi", "running", "public", "piste.jpg", "athlete.jpg",
                        "Sorties du dimanche à 6 h 30 au départ du rond-point. Tous niveaux, café après la course.")
    community(arena, "Five du jeudi soir", "football", "private", "footballeur.jpg", "espace.jpg",
              "Foot à 5 tous les jeudis à 19 h. Groupe fermé de joueurs réguliers.")
    communities.join(runners, arsene)
    communities.join(runners, awa)
    first = messaging.send(runners.conversation, paul, text="Bienvenue à tous ! Sortie dimanche 6 h 30, 10 km tranquilles.")
    messaging.send(runners.conversation, arsene, text="Présent ! Je ramène deux amis du quartier.", reply_to=first)
    direct = messaging.start_direct(arsene, paul)
    question = messaging.send(direct, arsene, text="Bonjour coach, vous auriez un créneau pour une séance individuelle ?")
    messaging.send(direct, paul, text="Bonjour Arsène ! Mardi 7 h au stade, ça te va ?", reply_to=question)

    # Modération et contact.
    file_report(reporter=awa, target=spam, reason="scam", details="Promesse de gains, demande de contact privé.")
    file_report(reporter=arsene, target=spam, reason="spam")
    ContactMessage.objects.create(name="Joël Tchami", email="joel@example.com", phone="690 00 11 22",
                                  subject="Partenariat salle de sport",
                                  message="Bonjour, je gère une salle à Kribi et j'aimerais rejoindre MITRUN.")
    report.add("signalements", 2)
    report.add("messages de contact")

    # Accueil et page À propos.
    for position, (title, label, text, picture, url) in enumerate((
        ("Semi-marathon de Douala : inscriptions ouvertes", "Événement", "21,1 km à travers Bonanjo et Akwa.", "athlete.jpg", semi.get_absolute_url()),
        ("Les nouvelles Volt 42", "Boutique", "Parfaites pour le bitume de Douala.", "boutique.jpg", products[0].get_absolute_url()),
        ("Rejoins les Runners de Bonamoussadi", "Communauté", "Sortie tous les dimanches à 6 h 30.", "communaute.jpg", runners.get_absolute_url()),
    )):
        item = FeaturedItem(title=title, label=label, text=text, url=url, position=position)
        item.image.save("une.jpg", photo(picture, width=1600, ratio=1.6), save=False)
        item.save()
    report.add("éléments à la une", 3)
    platform = PlatformSettings.load()
    if not platform.about_authors:
        platform.about_authors = "Équipe projet MITRUN\nPromotion 2026"
        platform.save()

    cache.clear()
    return report
