"""
Remplit les parties générées du dossier technique (livrable 3) à partir du code source :
- l'inventaire des modules de chaque application (taille et rôle, tiré des docstrings) ;
- le dictionnaire de données (chaque champ de chaque modèle).

    python docs/soutenance/_outils/inventaire.py docs/soutenance/03_Dossier_technique_MITRUN.md

Le texte situé entre <!-- auto:NOM:start --> et <!-- auto:NOM:end --> est remplacé ;
tout le reste du document est conservé tel quel.
"""
from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Rôle des fichiers « conventionnels » de Django quand le module n'a pas de docstring.
CONVENTIONS = {
    "models.py": "Modèles de données (tables, champs, contraintes, méthodes utiles)",
    "views.py": "Vues : reçoivent la requête, contrôlent les droits, appellent les services, rendent le gabarit ou du JSON",
    "forms.py": "Formulaires : champs, validation et messages d'erreur",
    "urls.py": "Routes de l'application (adresse → vue)",
    "admin.py": "Déclaration des modèles dans l'administration Django",
    "apps.py": "Configuration de l'application (nom, branchement des signaux et des paiements au démarrage)",
    "context_processors.py": "Variables ajoutées à tous les gabarits",
    "middleware.py": "Intergiciel exécuté à chaque requête",
    "decorators.py": "Décorateurs de contrôle d'accès des vues",
    "signals.py": "Signaux (réactions automatiques à un événement)",
    "backends.py": "Authentification par pseudo ou par e-mail",
}

DJANGO_TYPES = {
    "AutoField": "Entier auto", "BigAutoField": "Entier auto", "CharField": "Texte court", "TextField": "Texte long",
    "EmailField": "E-mail", "URLField": "Adresse web", "SlugField": "Slug", "BooleanField": "Booléen",
    "PositiveIntegerField": "Entier ≥ 0", "PositiveSmallIntegerField": "Petit entier ≥ 0", "IntegerField": "Entier",
    "SmallIntegerField": "Petit entier", "BigIntegerField": "Grand entier", "DecimalField": "Décimal",
    "DateTimeField": "Date et heure", "DateField": "Date", "TimeField": "Heure", "DurationField": "Durée",
    "ImageField": "Image", "FileField": "Fichier", "JSONField": "JSON", "UUIDField": "UUID",
    "GenericIPAddressField": "Adresse IP", "PositiveBigIntegerField": "Grand entier ≥ 0", "ForeignKey": "Clé étrangère", "OneToOneField": "Clé unique (1-1)",
    "ManyToManyField": "Plusieurs-à-plusieurs", "FloatField": "Réel",
    "GeneratedField": "Colonne calculée",
}


def first_sentence(doc: str) -> str:
    text = " ".join((doc or "").split())
    if not text:
        return ""
    match = re.match(r"(.+?\.)(\s|$)", text)
    sentence = match.group(1) if match else text
    if len(sentence) > 220:
        sentence = sentence[:217].rsplit(" ", 1)[0] + "…"
    return sentence.rstrip(":;").strip()


def modules() -> str:
    out = []
    for app in sorted(p for p in (ROOT / "apps").iterdir() if p.is_dir() and not p.name.startswith("__")):
        rows = []
        for f in sorted(app.rglob("*.py")):
            rel = f.relative_to(app).as_posix()
            if "migrations/" in rel or rel.startswith("tests/") or rel.endswith("__init__.py"):
                continue
            src = f.read_text(encoding="utf-8")
            try:
                doc = ast.get_docstring(ast.parse(src)) or ""
            except SyntaxError:
                doc = ""
            role = first_sentence(doc) or CONVENTIONS.get(f.name) or ""
            if not role and "templatetags" in rel:
                role = "Balises et filtres de gabarit"
            if not role and "management/commands" in rel:
                role = "Commande d'administration (manage.py)"
            role = role.replace("|", "/")
            rows.append(f"| `{rel}` | {len(src.splitlines())} | {role} |")
        tests = list((app / "tests").glob("test_*.py")) if (app / "tests").exists() else []
        count = sum(len(re.findall(r"^\s+def test_", t.read_text(encoding="utf-8"), re.M)) for t in tests)
        out.append(f"### `apps/{app.name}`\n")
        out.append(f"*{len(rows)} modules · {len(tests)} fichiers de tests · {count} tests*\n")
        out.append("| Fichier | Lignes | Rôle |\n|---|--:|---|")
        out.extend(rows)
        out.append("")
    return "\n".join(out)


def dictionary() -> str:
    import django

    django.setup()
    from django.apps import apps as registry
    from django.db import models

    out = []
    for config in sorted(registry.get_app_configs(), key=lambda c: c.name):
        if not config.name.startswith("apps."):
            continue
        model_list = [m for m in config.get_models() if not m._meta.abstract]
        if not model_list:
            continue
        out.append(f"### Application `{config.label}`\n")
        for model in model_list:
            meta = model._meta
            doc = first_sentence(model.__doc__ or "") if model.__doc__ and not model.__doc__.startswith(model.__name__ + "(") else ""
            out.append(f"#### {model.__name__} — table `{meta.db_table}`\n")
            if doc:
                out.append(f"*{doc}*\n")
            out.append("| Champ | Type | Description | Contraintes |\n|---|---|---|---|")
            for field in meta.get_fields():
                if field.auto_created and not field.concrete:
                    continue  # relations inverses
                constraints = []
                if isinstance(field, models.ManyToManyField):
                    kind = "Plusieurs-à-plusieurs"
                elif isinstance(field, models.GeneratedField):
                    kind = "Colonne calculée"
                    constraints.append("calculée par la base, vide hors condition")
                else:
                    kind = DJANGO_TYPES.get(field.get_internal_type(), field.get_internal_type())
                if getattr(field, "primary_key", False):
                    constraints.append("PK")
                if field.is_relation and field.related_model is not None:
                    target = field.related_model.__name__
                    on_delete = ""
                    remote = getattr(field, "remote_field", None)
                    if remote is not None and getattr(remote, "on_delete", None) is not None:
                        on_delete = {"CASCADE": "suppr. en cascade", "PROTECT": "protégée", "SET_NULL": "mise à vide"}.get(
                            remote.on_delete.__name__, remote.on_delete.__name__)
                    constraints.append(f"→ {target}" + (f" ({on_delete})" if on_delete else ""))
                if getattr(field, "unique", False) and not getattr(field, "primary_key", False):
                    constraints.append("unique")
                if getattr(field, "null", False):
                    constraints.append("vide possible")
                if getattr(field, "max_length", None) and kind in ("Texte court", "E-mail", "Adresse web", "Slug"):
                    constraints.append(f"{field.max_length} car. max")
                if getattr(field, "choices", None):
                    constraints.append(f"{len(field.choices)} valeurs")
                if getattr(field, "db_index", False) and not field.is_relation and not getattr(field, "unique", False):
                    constraints.append("indexé")
                label = str(getattr(field, "verbose_name", "") or "").replace("|", "/")
                out.append(f"| `{field.name}` | {kind} | {label} | {', '.join(constraints)} |")
            uniques = [c for c in meta.constraints if isinstance(c, models.UniqueConstraint)]
            for c in uniques:
                out.append(f"\n*Unicité : {', '.join(c.fields) or c.name}.*")
            out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------- Diagrammes entité-association

# Domaine → (tables : « application » ou « application.Modèle », sens de lecture du diagramme).
# Le sens (TB : de haut en bas, LR : de gauche à droite) est choisi pour que le diagramme
# tienne sur une page A4 avec un texte lisible (au moins 6 points à l'impression).
ERD_DOMAINS = {
    "comptes": (["accounts", "profiles", "notifications"], "LR"),
    "pro": (["professional_profiles"], "LR"),
    "finance": (["payments", "finance.PlatformSettings", "finance.LedgerEntry", "finance.Receipt"], "LR"),
    "options": (["finance.BoostSubscription", "finance.VerificationRequest", "finance.ReferralReward", "finance.ProClick"], "LR"),
    "activites": (["facilities", "bookings", "reviews", "offers"], "LR"),
    "boutique": (["marketplace"], "TB"),
    "publications": (["posts.Post", "posts.PostMedia", "posts.PostLike", "posts.Comment", "posts.CommentLike"], "LR"),
    "stories": (["posts.Story", "posts.StoryView", "posts.StoryReaction", "reports"], "LR"),
    "communaute": (["communities", "messaging", "events"], "LR"),
    "socle": (["core"], "LR"),
}

ERD_TYPES = {
    "Texte court": "string", "Texte long": "text", "E-mail": "string", "Adresse web": "string", "Slug": "string",
    "Booléen": "bool", "Décimal": "decimal", "Date et heure": "datetime", "Date": "date", "Heure": "time",
    "Image": "image", "Fichier": "file", "JSON": "json", "UUID": "uuid", "Adresse IP": "string", "Durée": "duration",
}

# Champs métier mis en avant dans les diagrammes (en plus des clés).
ERD_KEY_FIELDS = (
    "username", "email", "role", "status", "kind", "purpose", "method", "amount", "price", "gross", "commission",
    "net", "number", "title", "name", "slug", "stock", "hours", "start_at", "end_at", "starts_at", "ends_at",
    "sessions", "sessions_left", "rating", "reason", "action", "body", "text", "is_private", "capacity", "hourly_price",
    "commission_rate", "reference", "total", "quantity", "expires_at", "key", "page",
)


def erd(domain: str) -> str:
    import django

    django.setup()
    from django.apps import apps as registry
    from django.db import models

    entries, direction = ERD_DOMAINS[domain]
    inside = []
    for entry in entries:
        if "." in entry:
            inside.append(registry.get_model(entry))
        else:
            inside.extend(m for m in registry.get_app_config(entry).get_models() if not m._meta.abstract)
    names = {m.__name__ for m in inside}
    lines, stubs, relations = ["erDiagram"], set(), []
    for model in inside:
        attrs = []
        for field in model._meta.get_fields():
            if field.auto_created and not field.concrete:
                continue
            if getattr(field, "primary_key", False):
                attrs.append(f"    bigint {field.name} PK")
            elif field.is_relation and field.related_model is not None and field.concrete:
                target = field.related_model.__name__
                if target not in names:
                    stubs.add(target)
                if isinstance(field, models.ManyToManyField):
                    relations.append(f'  {target} }}o--o{{ {model.__name__} : "{field.name}"')
                    continue
                attrs.append(f"    bigint {field.name}_id FK")
                one = isinstance(field, models.OneToOneField)
                left = "|o" if field.null else "||"
                right = "o|" if one else "o{"
                relations.append(f'  {target} {left}--{right} {model.__name__} : "{field.name}"')
            elif field.name in ERD_KEY_FIELDS:
                kind = DJANGO_TYPES.get(field.get_internal_type(), "int")
                attrs.append(f"    {ERD_TYPES.get(kind, 'int')} {field.name}")
        lines.append(f"  {model.__name__} {{")
        lines.extend(attrs)
        lines.append("  }")
    for stub in sorted(stubs):
        lines.append(f'  {stub} {{\n    bigint id PK "table d\'une autre partie"\n  }}')
    lines.extend(relations)
    init = '%%{init: {"er": {"layoutDirection": "' + direction + '"}}}%%\n'
    return "```mermaid\n" + init + "\n".join(lines) + "\n```"


def main(target: str) -> None:
    path = Path(target)
    text = path.read_text(encoding="utf-8")
    builders = [("modules", modules), ("dictionnaire", dictionary)]
    builders += [(f"erd-{d}", (lambda d=d: erd(d))) for d in ERD_DOMAINS]
    for name, builder in builders:
        pattern = re.compile(rf"(<!-- auto:{name}:start -->).*?(<!-- auto:{name}:end -->)", re.S)
        if pattern.search(text):
            content = builder()
            text = pattern.sub(lambda m: f"{m.group(1)}\n\n{content}\n\n{m.group(2)}", text)
    path.write_text(text, encoding="utf-8")
    print(f"Parties générées mises à jour : {path}")


if __name__ == "__main__":
    main(sys.argv[1])
