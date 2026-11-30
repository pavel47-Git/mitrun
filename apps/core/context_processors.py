from django.conf import settings

from .navigation import FOOTER_LINKS, MAIN_NAV, build_links

THEMES = {"dark", "light"}


def get_theme(request) -> str:
    theme = request.COOKIES.get(settings.MITRUN_THEME_COOKIE, settings.MITRUN_THEME_DEFAULT)
    return theme if theme in THEMES else settings.MITRUN_THEME_DEFAULT


def site(request):
    phone = settings.MITRUN_CONTACT_PHONE
    return {
        "theme": get_theme(request),
        "theme_cookie": settings.MITRUN_THEME_COOKIE,
        "nav_items": build_links(MAIN_NAV, request.path),
        "footer_links": [link for link in build_links(FOOTER_LINKS, request.path) if link["url"]],
        "contact_form": _contact_form(request),
        "site": {
            "name": settings.MITRUN_SITE_NAME,
            "phone": phone,
            "phone_href": "tel:" + phone.replace(" ", ""),
            "email": settings.MITRUN_CONTACT_EMAIL,
            "currency": settings.MITRUN_CURRENCY,
        },
    }


def _contact_form(request):
    """Formulaire de contact du pied de page, pré-rempli pour un membre connecté."""
    from .forms import ContactForm

    user = getattr(request, "user", None)
    initial = {}
    if user is not None and user.is_authenticated:
        initial = {"name": user.display_name, "email": user.email}
    return ContactForm(initial=initial, auto_id="footer_%s")
