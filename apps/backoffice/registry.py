"""
Registre des sections du back-office (cahier des charges 11.3).

Chaque section décrit une table : colonnes de la liste, champs de recherche,
filtres, champs modifiables, droits (création, modification, suppression) et
actions métier (Approuver, Masquer…). Les vues génériques de views.py lisent ce
registre : ajouter une section ne demande aucune nouvelle vue.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

PER_PAGE = 25

PERIODS = (
    ("7", "7 derniers jours"),
    ("30", "30 derniers jours"),
    ("90", "90 derniers jours"),
    ("365", "12 derniers mois"),
)


@dataclass(frozen=True)
class Column:
    """Une colonne de liste. `accessor` : chemin « user.username », nom de champ ou fonction(obj)."""

    accessor: str | Callable
    label: str
    kind: str = "text"  # text, title, user, money, date, datetime, bool, status, image, number, code

    def value(self, obj):
        if callable(self.accessor):
            return self.accessor(obj)
        current = obj
        for part in self.accessor.split("."):
            if current is None:
                return None
            current = getattr(current, part, None)
            if callable(current) and not hasattr(current, "_meta"):
                current = current()
        return current


@dataclass(frozen=True)
class Filter:
    """Filtre par valeur d'un champ à choix ou booléen (lu dans la requête par son nom)."""

    field: str
    label: str
    choices: tuple = ()
    lookup: Callable | None = None  # filtre calculé : lookup(queryset, valeur), avec `choices`

    def options(self, model) -> list[tuple[str, str]]:
        if self.choices:
            return [(str(value), str(label)) for value, label in self.choices]
        model_field = model._meta.get_field(self.field)
        if model_field.get_internal_type() == "BooleanField":
            return [("1", "Oui"), ("0", "Non")]
        return [(str(value), str(label)) for value, label in model_field.choices]

    def apply(self, queryset, raw: str):
        if self.lookup is not None:
            if raw not in {str(value) for value, _ in self.choices}:
                return queryset
            return self.lookup(queryset, raw)
        model_field = queryset.model._meta.get_field(self.field)
        if model_field.get_internal_type() == "BooleanField":
            if raw not in ("0", "1"):
                return queryset
            return queryset.filter(**{self.field: raw == "1"})
        allowed = {value for value, _ in self.options(queryset.model)}
        if raw not in allowed:
            return queryset
        return queryset.filter(**{self.field: raw})


@dataclass(frozen=True)
class Action:
    """
    Action métier sur un élément (bouton). `handler(request, obj, message)` applique la
    décision et renvoie le texte de confirmation ; il lève BackofficeError en cas de refus.
    """

    name: str
    label: str
    handler: Callable
    icon: str = "check"
    style: str = "soft"  # primary, soft, danger
    when: Callable = lambda obj: True
    message_label: str = ""  # vide : pas de message ; sinon libellé du champ
    message_required: bool = False

    def available(self, obj) -> bool:
        return bool(self.when(obj))


class BackofficeError(Exception):
    """Refus d'une action du back-office, expliqué à l'équipe."""


@dataclass
class Section:
    key: str
    label: str
    singular: str
    group: str
    icon: str
    model: type
    columns: list[Column]
    search: list[str] = field(default_factory=list)
    filters: list[Filter] = field(default_factory=list)
    fields: list[str] = field(default_factory=list)  # modifiables ; vide = lecture seule
    create_fields: list[str] | None = None  # à la création, si différents
    can_create: bool = True
    can_delete: bool = True
    readonly: bool = False
    create_note: str = ""  # pourquoi la création se fait ailleurs
    date_field: str = "created_at"
    ordering: tuple = ("-pk",)
    related: tuple = ()
    actions: list[Action] = field(default_factory=list)
    detail_fields: list[str] | None = None
    page_url: str = ""  # nom d'URL d'une page dédiée remplaçant la liste générique
    public_url: Callable | None = None
    form_class: type | None = None
    create_form_class: type | None = None
    hint: str = ""
    file_kinds: dict = field(default_factory=dict)  # champ fichier -> image / video
    panel: Callable | None = None  # encart HTML affiché au-dessus de la liste (état en direct)

    def __post_init__(self):
        if self.readonly:
            self.can_create = False
            self.can_delete = False
            self.fields = []

    # --- Lecture -----------------------------------------------------------------------------

    @property
    def can_edit(self) -> bool:
        return bool(self.fields) and not self.readonly

    def base_queryset(self):
        queryset = self.model._default_manager.all()
        if self.related:
            queryset = queryset.select_related(*self.related)
        return queryset.order_by(*self.ordering)

    def search_queryset(self, queryset, query: str):
        words = [word for word in (query or "").split() if word][:6]
        if not words or not self.search:
            return queryset
        for word in words:
            condition = Q()
            for lookup in self.search:
                if lookup.endswith("__exact"):
                    if word.isdigit():
                        condition |= Q(**{lookup: int(word)})
                    continue
                condition |= Q(**{f"{lookup}__icontains": word})
            queryset = queryset.filter(condition)
        return queryset

    def period_queryset(self, queryset, period: str):
        if not self.date_field or period not in dict(PERIODS):
            return queryset
        since = timezone.now() - timedelta(days=int(period))
        return queryset.filter(**{f"{self.date_field}__gte": since})

    def object_title(self, obj) -> str:
        return str(obj)

    def link(self, obj) -> str:
        if self.public_url is None:
            return ""
        try:
            return self.public_url(obj) or ""
        except Exception:  # noqa: BLE001 - un lien public manquant ne doit pas casser la page
            return ""

    def action(self, name: str) -> Action | None:
        return next((item for item in self.actions if item.name == name), None)


@dataclass(frozen=True)
class Group:
    key: str
    label: str
    icon: str


# Rubriques du menu, dans l'ordre (le tableau de bord général est au-dessus).
GROUPS = (
    Group("medias", "Gestion des médias", "image"),
    Group("membres", "Utilisateurs et comptes", "users"),
    Group("contenus", "Communauté", "message"),
    Group("evenements", "Événements", "trophy"),
    Group("coachs", "Coachs et réservations", "stopwatch"),
    Group("espaces", "Espaces sportifs", "map-pin"),
    Group("boutique", "Boutique et commandes", "cart"),
    Group("argent", "Finances", "shield"),
    Group("rapports", "Statistiques et rapports", "chart"),
)

_SECTIONS: dict[str, Section] = {}


def register(section: Section) -> Section:
    if section.key in _SECTIONS:
        raise ValueError(f"Section déjà enregistrée : {section.key}")
    _SECTIONS[section.key] = section
    return section


def get_section(key: str) -> Section | None:
    _load()
    return _SECTIONS.get(key)


def all_sections() -> list[Section]:
    _load()
    return list(_SECTIONS.values())


def grouped_sections() -> list[tuple[Group, list[Section]]]:
    _load()
    return [(group, [s for s in _SECTIONS.values() if s.group == group.key]) for group in GROUPS]


def _load():
    if not _SECTIONS:
        from . import sections  # noqa: F401 - l'import enregistre les sections
