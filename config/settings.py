"""
Réglages Django du projet MITRUN.

Toutes les valeurs sensibles proviennent du fichier .env (voir .env.example).
"""

import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP

from .env import env, env_bool, env_int, env_list, load_env_file

BASE_DIR = Path(__file__).resolve().parent.parent
load_env_file(BASE_DIR / ".env")

# --------------------------------------------------------------------------
# Base
# --------------------------------------------------------------------------
SECRET_KEY = env("MITRUN_SECRET_KEY", required=True)
DEBUG = env_bool("MITRUN_DEBUG", False)
ALLOWED_HOSTS = env_list("MITRUN_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")
CSRF_TRUSTED_ORIGINS = env_list("MITRUN_CSRF_TRUSTED_ORIGINS", "")

# HTTPS actif en production : cookies sécurisés, redirection et HSTS.
MITRUN_HTTPS = env_bool("MITRUN_HTTPS", not DEBUG)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Applications MITRUN
    "apps.core",
    "apps.accounts",
    "apps.profiles",
    "apps.professional_profiles",
    "apps.notifications",
    "apps.payments",
    "apps.finance",
    "apps.facilities",
    "apps.bookings",
    "apps.reviews",
    "apps.offers",
    "apps.marketplace",
    "apps.posts",
    "apps.reports",
    "apps.communities",
    "apps.messaging",
    "apps.events",
    "apps.pro_space",
    "apps.backoffice",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "apps.professional_profiles.middleware.ActiveModeMiddleware",
    "apps.core.middleware.ReminderMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csp",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site",
                "apps.professional_profiles.context_processors.account_modes",
                "apps.notifications.context_processors.notifications",
                "apps.marketplace.context_processors.cart",
                "apps.messaging.context_processors.messages_badge",
            ],
        },
    },
]

# --------------------------------------------------------------------------
# Base de données : MySQL (par défaut), ou SQLite pour une démonstration sans serveur
# (MITRUN_DB_ENGINE=sqlite). Les accès MySQL viennent du fichier .env.
# --------------------------------------------------------------------------
MITRUN_DB_ENGINE = env("MITRUN_DB_ENGINE", "mysql").strip().lower()

if MITRUN_DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {"timeout": 20},
        }
    }
elif MITRUN_DB_ENGINE == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("MITRUN_DB_NAME", "mitrun"),
            "USER": env("MITRUN_DB_USER", "mitrun"),
            "PASSWORD": env("MITRUN_DB_PASSWORD", ""),
            "HOST": env("MITRUN_DB_HOST", "127.0.0.1"),
            "PORT": env("MITRUN_DB_PORT", "3306"),
            # MySQL ne gère pas les fuseaux horaires : les dates y sont enregistrées à l'heure
            # du Cameroun (sans heure d'été), ce qui évite d'avoir à charger les tables de
            # fuseaux de MySQL pour les statistiques jour par jour.
            "TIME_ZONE": "Africa/Douala",
            "CONN_MAX_AGE": env_int("MITRUN_DB_CONN_MAX_AGE", 60),
            "OPTIONS": {
                "charset": "utf8mb4",
                # InnoDB : transactions, clés étrangères et verrous de ligne (indispensables aux
                # paiements). Certaines installations (WAMP) créent sinon des tables MyISAM.
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES', default_storage_engine=INNODB",
            },
            "TEST": {"CHARSET": "utf8mb4", "COLLATION": "utf8mb4_unicode_ci"},
        }
    }
else:
    raise ImproperlyConfigured("MITRUN_DB_ENGINE doit valoir « mysql » ou « sqlite ».")

AUTH_USER_MODEL = "accounts.User"

# Connexion par pseudo ou par e-mail.
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.UsernameOrEmailBackend"]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# Verrouillage : 15 minutes après 5 échecs (RG02).
MITRUN_LOGIN_MAX_FAILURES = 5
MITRUN_LOGIN_LOCK_MINUTES = 15

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Tests automatisés uniquement : hachage rapide des mots de passe (jamais utilisé en production).
if len(sys.argv) > 1 and sys.argv[1] == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# --------------------------------------------------------------------------
# Langue, fuseau horaire
# --------------------------------------------------------------------------
# Lien « mot de passe oublié » valable 2 heures.
PASSWORD_RESET_TIMEOUT = 2 * 3600

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Douala"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------
# Fichiers statiques et médias
# --------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# En développement, chaque CSS/JS porte sa date de modification (?v=…) : le navigateur
# recharge automatiquement un fichier modifié. En production, le stockage standard de Django.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "apps.core.storage.VersionedStaticFilesStorage"
        if DEBUG
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Les fichiers plus lourds que 5 Mo passent par un fichier temporaire.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
# Corps de requête hors fichiers (formulaires, JSON).
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o644

# --------------------------------------------------------------------------
# Cache (sert aussi à la limitation du nombre de requêtes)
# --------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "mitrun-default",
    }
}

# --------------------------------------------------------------------------
# Sécurité
# --------------------------------------------------------------------------
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CSP.NONCE],
    "style-src": [CSP.SELF, CSP.NONCE, "https://fonts.googleapis.com"],
    "font-src": [CSP.SELF, "https://fonts.gstatic.com", "data:"],
    "img-src": [CSP.SELF, "data:", "blob:"],
    "media-src": [CSP.SELF, "blob:"],
    "connect-src": [CSP.SELF],
    "worker-src": [CSP.SELF, "blob:"],
    "manifest-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = MITRUN_HTTPS
CSRF_COOKIE_SECURE = MITRUN_HTTPS

if MITRUN_HTTPS:
    SECURE_SSL_REDIRECT = env_bool("MITRUN_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = env_int("MITRUN_HSTS_SECONDS", 31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False
    if env_bool("MITRUN_BEHIND_PROXY", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Paiements simulés : actifs uniquement en développement (MITRUN_DEBUG=1), sauf réglage contraire.
MITRUN_PAYMENT_SIMULATION = env_bool("MITRUN_PAYMENT_SIMULATION", DEBUG)

# Autorisations du navigateur : le micro sert aux messages vocaux du chat.
MITRUN_PERMISSIONS_POLICY = (
    "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
    "magnetometer=(), microphone=(self), payment=(), usb=()"
)

# Adresse IP du client : n'utiliser X-Forwarded-For que derrière un proxy de confiance.
MITRUN_TRUST_X_FORWARDED_FOR = env_bool("MITRUN_BEHIND_PROXY", False)

# Limitation du nombre de requêtes : (nombre maximal, fenêtre en secondes).
MITRUN_RATE_LIMITS = {
    "login": (10, 60),
    "register": (10, 3600),
    "password_reset": (5, 3600),
    "contact": (5, 3600),
    "search": (60, 60),
    "chat": (120, 60),
    "stories": (30, 3600),
    "payments": (20, 60),
    "cart": (60, 60),
    "orders": (20, 60),
    "posts": (20, 3600),
    "comments": (30, 300),
    "likes": (120, 60),
    "reports": (10, 3600),
}

# --------------------------------------------------------------------------
# E-mail : SMTP si configuré, console sinon
# --------------------------------------------------------------------------
EMAIL_HOST = env("MITRUN_EMAIL_HOST")
if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = env_int("MITRUN_EMAIL_PORT", 587)
    EMAIL_HOST_USER = env("MITRUN_EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env("MITRUN_EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = env_bool("MITRUN_EMAIL_USE_TLS", True)
    EMAIL_TIMEOUT = 15
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

DEFAULT_FROM_EMAIL = env("MITRUN_DEFAULT_FROM_EMAIL", "MITRUN <mitrun@gmail.com>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# --------------------------------------------------------------------------
# Paramètres propres à MITRUN
# --------------------------------------------------------------------------
MITRUN_SITE_NAME = "MITRUN"
MITRUN_CONTACT_EMAIL = env("MITRUN_CONTACT_EMAIL", "mitrun@gmail.com")
MITRUN_CONTACT_PHONE = "+237 657 318 872"
MITRUN_CURRENCY = "XAF"
MITRUN_THEME_COOKIE = "mitrun_theme"
MITRUN_THEME_DEFAULT = "dark"
MITRUN_TERMS_VERSION = "2026-11"
MITRUN_PRO_TERMS_VERSION = "2026-11"

# --------------------------------------------------------------------------
# Journalisation
# --------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[{asctime}] {levelname} {name} : {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "mitrun": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
