import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = True
TIME_ZONE = "Europe/Moscow"
USE_TZ = True
ALLOWED_HOSTS = []

ROOT_URLCONF = "apivalidator.config.urls"

STATIC_URL = "/static/"
STATICFILES_DIRS = [
    BASE_DIR / "static",
]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "django.contrib.sessions",
    "rest_framework",
    "apivalidator.peers",
    "apivalidator.rules",
    "apivalidator.checks",
    "apivalidator.devices",
    "apivalidator.pages",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {}
    }
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",
    }
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apivalidator.peers.authentication.PeerAuthentication",
        "apivalidator.devices.authentication.DeviceSessionAuthentication",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "checks": "60/min",
        "playground": "20/min",
        "rules": "30/min",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable is not set")

API_KEY_PEPPER = os.environ.get("API_KEY_PEPPER")
if not API_KEY_PEPPER:
    raise ValueError("API_KEY_PEPPER environment variable is not set")
