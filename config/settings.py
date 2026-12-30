import base64
import binascii
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from config.environment import read_mount

BASE_DIR = Path(__file__).resolve().parent.parent

environment = os.getenv("DJANGO_ENV", "development")
if environment not in {"production", "development", "test"}:
    raise ImproperlyConfigured("Unknown DJANGO_ENV.")
production = environment == "production"
if not production and ("RENDER" in os.environ or "RENDER_EXTERNAL_HOSTNAME" in os.environ):
    raise ImproperlyConfigured("Render requires DJANGO_ENV=production.")
env = os.environ
if env_file := env.get("DJANGO_ENV_FILE"):
    if production:
        raise ImproperlyConfigured("Production requires host-managed secrets.")
    env = read_mount(env_file) | os.environ
    if not env.get("DJANGO_SECRET_KEY", "").strip():
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required when using a mount.")

if production:
    DEBUG = False
    SECRET_KEY = env.get("DJANGO_SECRET_KEY", "")
    # Render encodes 32 random bytes as 44 base64 characters. Hex preserves
    # all 256 bits and meets Django's minimum character count.
    if len(SECRET_KEY) == 44:
        try:
            raw_key = base64.b64decode(SECRET_KEY, validate=True)
        except binascii.Error as exc:
            raise ImproperlyConfigured("Invalid Render secret format.") from exc
        if len(raw_key) != 32 or len(set(raw_key)) < 5:
            raise ImproperlyConfigured("Expected a random 256-bit Render secret.")
        SECRET_KEY = raw_key.hex()
        del raw_key
    if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
        raise ImproperlyConfigured("Set a strong production DJANGO_SECRET_KEY.")
    hostname = env.get("RENDER_EXTERNAL_HOSTNAME", "")
    if not hostname or "*" in hostname or "," in hostname:
        raise ImproperlyConfigured("An explicit Render hostname is required.")
    ALLOWED_HOSTS = [hostname]
    # Render terminates TLS at its reverse proxy.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
else:
    SECRET_KEY = env.get("DJANGO_SECRET_KEY", "development-only-change-before-deployment")
    DEBUG = env.get("DJANGO_DEBUG", "true").lower() == "true"
    ALLOWED_HOSTS = env.get("DJANGO_ALLOWED_HOSTS", "*").split(",")
del env

INSTALLED_APPS = [
    "starter",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = []
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
