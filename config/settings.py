"""The EJDH Review App runs on one computer for one person: no database, no accounts, no admin."""

from pathlib import Path

APP_VERSION: str = "1.2.2"  # bump on every release; scripts/start.py compares it with GitHub
REPOSITORY_URL: str = "https://github.com/U01234567/ejdh-review-app"

BASE_DIR = Path(__file__).resolve().parent.parent

# Only reachable from this computer (manage.py review binds to 127.0.0.1), so a fixed key is fine.
SECRET_KEY = "ejdh-review-app-local-only"
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = ["review"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request", "review.context.app"]},
}]
DATABASES = {}
USE_TZ = True
TIME_ZONE = "Europe/Amsterdam"
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024  # manuscripts with many figures
