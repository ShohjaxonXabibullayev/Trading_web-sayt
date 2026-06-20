import os
from pathlib import Path

import environ
from datetime import timedelta

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
# .env faylini o'qish
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))

# SECRET KEY (.env dan olinadi, default yo'q - .env bo'lmasa xato beradi)
SECRET_KEY = env("SECRET_KEY")

# Application definition
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "django_filters",
]

LOCAL_APPS = [
    "common",
    "core",
    "users",
    "competitions",
    "payments",
    "trading",
    "leaderboard",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "Trading_web_sayt.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "Trading_web_sayt.wsgi.application"
ASGI_APPLICATION = "Trading_web_sayt.asgi.application"

# Custom User model
AUTH_USER_MODEL = "users.User"

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

# Static & Media files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.AllowAny",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

CORS_ALLOW_ALL_ORIGINS = env.bool("CORS_ALLOW_ALL_ORIGINS", default=False)
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
}

# === Payme To'lov Tizimi ===
PAYME_MERCHANT_ID = env("PAYME_MERCHANT_ID", default="")
PAYME_KEY = env("PAYME_KEY", default="")
PAYME_IS_TEST_MODE = env.bool("PAYME_IS_TEST_MODE", default=True)

# Buyurtma muddati (daqiqalarda)
ORDER_EXPIRY_MINUTES = env.int("ORDER_EXPIRY_MINUTES", default=15)

# === Logging ===
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name}: {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file_payments': {
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'payments.log',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'payments': {
            'handlers': ['console', 'file_payments'],
            'level': 'INFO',
            'propagate': False,
        },
        'payments.payme': {
            'handlers': ['console', 'file_payments'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}

# drf-spectacular (Swagger / OpenAPI) — Bearer JWT
# Swagger UI da Authorize: faqat token ni yozing (Bearer so'zini yozmaslik), masalan: eyJhbGciOiJIUzI1...
SPECTACULAR_SETTINGS = {
    "TITLE": "Trading Excellence API",
    "DESCRIPTION": (
        "Trading musobaqa platformasi uchun API hujjatlari.\n\n"
        "## Autentifikatsiya\n"
        "1. `/api/users/register/` yoki `/api/users/login/` orqali **access token** oling.\n"
        "2. Yuqoridagi **Authorize** tugmasini bosib, token ni kiriting (Bearer so'zisiz).\n"
        "3. Barcha so'rovlar avtomatik autentifikatsiya bo'ladi."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Swagger UI da taglarni belgilangan tartibda ko'rsatish
    "TAGS": [
        {"name": "Auth", "description": "Ro'yxatdan o'tish, kirish, chiqish va parol boshqaruvi."},
        {"name": "Competitions", "description": "Musobaqalar ro'yxati va batafsil ma'lumot."},
        {"name": "Payments", "description": "To'lov buyurtmalari va Payme integratsiya."},
        {"name": "Trading", "description": "Challenge va Trading akkauntlar."},
    ],
    "COMPONENT_SECURITY_SCHEMES": {
        "bearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Login/Register dan olingan access token. Authorize da faqat token ni kiriting (Bearer siz).",
        }
    },
    "SECURITY": [{"bearerAuth": []}],
    "SWAGGER_UI_SETTINGS": {
        "deepLinking": True,
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "docExpansion": "none",
        "filter": True,
        "tagsSorter": "alpha",
    },
    # Path parametr {id} ni integer sifatida belgilash
    "SCHEMA_PATH_REGEX": r"/api/.*",
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
    ],
}

