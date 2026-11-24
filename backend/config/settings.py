"""Django settings for the Bible Story AI backend.

All environment-specific values come from environment variables (or a .env file
at the repository root) via django-environ.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173"]),
    DEFAULT_TRANSLATION=(str, "NKJV"),
    FALLBACK_TRANSLATION=(str, "BSB"),
    AI_PROVIDER=(str, "fake"),
    GENERATE_THROTTLE_RATE=(str, "60/hour"),
)
environ.Env.read_env(REPO_ROOT / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    # First so its runserver (default port 8001) overrides staticfiles' one.
    "apps.core",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
    # Project apps
    "apps.users",
    "apps.bible",
    "apps.age_groups",
    "apps.stories",
    "apps.worksheets",
    "apps.reading_plans",
    "apps.ai_requests",
    "apps.assistant",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- REST framework -------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # Applied only to AI generation endpoints (see apps.core.throttling).
    "DEFAULT_THROTTLE_RATES": {"generate": env("GENERATE_THROTTLE_RATE")},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Bible Story AI API",
    "DESCRIPTION": "AI-powered children's Bible story & worksheet generator.",
    "VERSION": "0.3.0",
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "ReadingLevelEnum": "apps.age_groups.models.ReadingLevel",
        "TranslationEnum": "apps.core.translations.Translation",
    },
}

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")

# --- Project settings -----------------------------------------------------
# Supported translations: KJV, BSB (public domain) and NKJV (copyrighted,
# curated passages only, loaded from a private git-ignored file).
SUPPORTED_TRANSLATIONS = ["KJV", "BSB", "NKJV"]
DEFAULT_TRANSLATION = env("DEFAULT_TRANSLATION")
FALLBACK_TRANSLATION = env("FALLBACK_TRANSLATION")

# Bible text files (see backend/data/README.md). NKJV is a private, git-ignored
# file of curated story passages, capped at the 500-verse free-use limit.
BIBLE_DATA_DIR = BASE_DIR / "data" / "bibles"
NKJV_FILE = env.path("NKJV_FILE", default=str(BASE_DIR / "data" / "private" / "nkjv.tsv"))
NKJV_MAX_VERSES = 500

# "fake" (deterministic, used in CI), "ollama", "foundry" or "huggingface".
AI_PROVIDER = env("AI_PROVIDER")
