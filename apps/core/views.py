from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import DesignDemoForm
from .http import is_ajax
from .ratelimit import rate_limit
from .navigation import optional_reverse

RUBRIQUES = (
    "Coachs",
    "Espaces sportifs",
    "Boutique",
    "Communautés",
    "Événements",
    "Stories",
    "Publications",
    "Booster",
)

# Section « Tout en un » : quatre cartes cliquables (cahier des charges, 4.2).
ALL_IN_ONE = (
    {
        "index": "01",
        "title": "Coachs",
        "text": "Des coachs validés par l'équipe, par discipline et par ville. Forfaits de séances et abonnements de coaching.",
        "route": "profiles:coach_list",
        "image": "img/photos/coach.jpg",
        "alt": "Un coach échange avec deux athlètes sur une piste d'athlétisme",
        "layout": "tall",
        "mono": True,
    },
    {
        "index": "02",
        "title": "Espaces",
        "text": "Terrains, salles, piscines et courts à réserver à l'heure.",
        "route": "facilities:list",
        "image": "img/photos/espace.jpg",
        "alt": "Un terrain de basket couvert",
        "layout": "mid",
        "mono": True,
    },
    {
        "index": "03",
        "title": "Boutique",
        "text": "Équipement neuf ou d'occasion, avec reçu.",
        "route": "marketplace:product_list",
        "image": "img/photos/boutique.jpg",
        "alt": "Une chaussure de sport vert fluo sur fond vert",
        "layout": "small",
        "mono": False,
    },
    {
        "index": "04",
        "title": "Communautés",
        "text": "Rejoins les groupes de ton sport, discute et organise tes sorties.",
        "route": "communities:list",
        "image": "img/photos/communaute.jpg",
        "alt": "Des jeunes jouent au football sur un terrain de sable",
        "layout": "wide",
        "mono": True,
    },
)


def all_in_one_cards() -> list[dict]:
    return [{**card, "url": optional_reverse(card["route"])} for card in ALL_IN_ONE]


def home(request):
    from . import home as sections

    story_rail = None
    if optional_reverse("posts:feed"):
        from apps.posts.services import story_rail as build_rail

        story_rail = build_rail(request)
    return render(
        request,
        "core/home.html",
        {
            "counters": sections.platform_counters(),
            "rubriques": RUBRIQUES,
            "all_in_one": all_in_one_cards(),
            "story_rail": story_rail,
            "featured": sections.featured_items(),
            "coaches": sections.home_coaches(),
            "events": sections.home_events(),
            "facilities": sections.home_facilities(),
            "products": sections.home_products(),
            "booster": sections.booster_card(request.user),
        },
    )


def about(request):
    """Découvrir Mitrun : l'idée, les auteurs, l'offre, les bienfaits du sport, le modèle, les compteurs."""
    from .home import about_context

    return render(request, "core/about.html", about_context())


@require_http_methods(["GET", "POST"])
def design_system(request):
    """Vitrine des composants. Disponible uniquement en développement."""
    if not settings.DEBUG:
        raise Http404
    form = DesignDemoForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            messages.success(request, "Formulaire valide : la démonstration fonctionne.")
            return redirect("core:design_system")
        messages.error(request, "Le formulaire contient des erreurs.")
    swatches = [
        ("Fond", "--c-bg", "sw-bg"),
        ("Surface", "--c-surface", "sw-surface"),
        ("Surface 2", "--c-surface-2", "sw-surface-2"),
        ("Texte", "--c-text", "sw-text"),
        ("Texte secondaire", "--c-text-2", "sw-text-2"),
        ("Vert de marque", "--c-brand", "sw-brand"),
        ("Vert texte", "--c-brand-text", "sw-brand-text"),
        ("Danger", "--c-danger", "sw-danger"),
        ("Jour réservé", "--c-booked", "sw-booked"),
    ]
    return render(request, "core/design_system.html", {"form": form, "swatches": swatches})


def terms(request):
    """Conditions générales d'utilisation (membres)."""
    return render(
        request,
        "core/terms.html",
        {"version": settings.MITRUN_TERMS_VERSION, "contact_email": settings.MITRUN_CONTACT_EMAIL},
    )


def pro_terms(request):
    """Conditions professionnelles (coachs, espaces, vendeurs, organisateurs)."""
    return render(
        request,
        "core/pro_terms.html",
        {"version": settings.MITRUN_PRO_TERMS_VERSION, "contact_email": settings.MITRUN_CONTACT_EMAIL},
    )


@require_GET
@rate_limit("search", methods=("GET",))
def search(request):
    """Recherche globale (9.4), ouverte aux visiteurs."""
    from .search import search as run_search, words_of

    query = (request.GET.get("q") or "").strip()[:120]
    sections = run_search(query, request.user) if query else []
    context = {
        "query": query,
        "sections": sections,
        "found": [section for section in sections if section.total],
        "total": sum(section.total for section in sections),
        "too_short": bool(query) and not words_of(query),
    }
    if is_ajax(request) and request.GET.get("fragment"):
        return render(request, "core/_search_results.html", context)
    return render(request, "core/search.html", context)


@require_http_methods(["GET", "POST"])
@rate_limit("contact")
def contact(request):
    """Formulaire de contact : message enregistré, envoyé par e-mail à l'équipe, notification aux membres de l'équipe."""
    from django.core.mail import send_mail
    from django.urls import reverse

    from apps.notifications.models import Notification
    from apps.notifications.services import notify_staff

    from .forms import ContactForm
    from .models import ContactMessage
    from .security import client_ip, next_url_from_request

    initial = {}
    if request.user.is_authenticated:
        initial = {"name": request.user.display_name, "email": request.user.email, "phone": getattr(request.user, "phone", "")}
    form = ContactForm(request.POST or None, initial=initial)
    back = next_url_from_request(request, fallback=reverse("core:contact"))
    if request.method == "POST":
        if form.is_valid():
            data = form.cleaned_data
            message = ContactMessage.objects.create(
                name=data["name"], email=data["email"], phone=data["phone"], subject=data["subject"], message=data["message"],
                user=request.user if request.user.is_authenticated else None, ip_address=client_ip(request),
            )
            try:
                send_mail(
                    f"[MITRUN] {data['subject'] or 'Message de contact'} · {data['name']}",
                    f"{data['message']}\n\n— {data['name']} <{data['email']}> {data['phone']}",
                    settings.DEFAULT_FROM_EMAIL,
                    [settings.MITRUN_CONTACT_EMAIL],
                    fail_silently=False,
                )
            except Exception:  # le message reste enregistré et visible par l'équipe
                import logging

                logging.getLogger("mitrun.contact").exception("Envoi de l'e-mail de contact n° %s impossible", message.pk)
            notify_staff(
                Notification.Kind.SYSTEM,
                f"Nouveau message de contact : {data['name']}",
                (data["subject"] + " · " if data["subject"] else "") + data["message"][:200],
                url=reverse("backoffice:detail", args=["messages-contact", message.pk]),
            )
            if is_ajax(request):
                from django.http import JsonResponse

                return JsonResponse({"ok": True, "message": "Merci ! Ton message est bien parti, l'équipe te répond vite."})
            messages.success(request, "Merci ! Ton message est bien parti, l'équipe te répond vite.")
            return redirect(back)
        if is_ajax(request):
            from django.http import JsonResponse

            errors = {name: [str(e) for e in errs] for name, errs in form.errors.items()}
            return JsonResponse({"ok": False, "error": "Vérifie les champs du formulaire.", "errors": errors}, status=400)
    return render(request, "core/contact.html", {"form": form}, status=400 if request.method == "POST" else 200)
