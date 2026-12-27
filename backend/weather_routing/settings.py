"""
Settings for weather_routing.

Pattern mirrors the Tupack backend: env-gated prod config vs permissive dev
defaults. Secrets live in `.env` (loaded via django-environ-ish simple parser)
or the shell.
"""

from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name, default=False):
    v = os.environ.get(name)
    if v is None:
        return default
    return v.lower() in ("1", "true", "yes", "on")


DOCKER_IS_ENABLED = _env_bool("DOCKER_IS_ENABLED", False)

if DOCKER_IS_ENABLED:
    SECRET_KEY = os.environ["SECRET_KEY"]
    DEBUG = _env_bool("DEBUG", False)
    ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
else:
    SECRET_KEY = "django-insecure-dev-only-not-for-prod-change-me"
    DEBUG = True
    ALLOWED_HOSTS = ["*"]

if DOCKER_IS_ENABLED:
    CORS_ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if o.strip()]
else:
    CORS_ALLOWED_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
CORS_ALLOW_CREDENTIALS = False

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "routing",
    "weather",
    "recommend",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "weather_routing.urls"
WSGI_APPLICATION = "weather_routing.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": []},
}]

# No real database needed for this app — everything is stateless request/response.
# We still need the Django ORM for admin/contrib migrations to not error out, so
# we point at SQLite. In Docker we use /tmp which is fine for an ephemeral
# evaluation workload.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "UNAUTHENTICATED_USER": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Weather-Aware Truck Routing",
    "DESCRIPTION": "Spotter FS assessment — Django + DRF backend.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Third-party keys
TOMTOM_API_KEY = os.environ.get("TOMTOM_API_KEY", "")

# Weather cache. LocMem is fine for a single-process dev/eval; swap to
# django-redis in docker-compose if horizontally scaled.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "weather-cache",
        "OPTIONS": {"MAX_ENTRIES": 10000},
    }
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
