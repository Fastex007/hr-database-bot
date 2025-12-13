import os
from pathlib import Path
from environs import Env

env = Env()
env.read_env()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env.str("SECRET_KEY", default="django-insecure-hr-database-bot-secret-key-change-in-production")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env.bool("DJANGO_DEBUG", default=True)

ALLOWED_HOSTS = ["*"]

# Application definition
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

LIBS = [
    "ninja_extra",
    "corsheaders",
    "huey.contrib.djhuey",
]

PROJECT_APPS = [
    "core",
]

INSTALLED_APPS = DJANGO_APPS + LIBS + PROJECT_APPS

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env.str("DB_BASE", default="hr_bot_db"),
        "USER": env.str("DB_USER", default="dev"),
        "PASSWORD": env.str("DB_PASS", default="dev"),
        "HOST": env.str("DB_HOST", default="localhost"),
        "PORT": env.int("DB_PORT", default=5432),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Redis configuration
REDIS_HOST = env.str("REDIS_HOST", default="localhost")
REDIS_PORT = env.int("REDIS_PORT", default=6379)
REDIS_DB = env.int("REDIS_DB", default=0)

# Huey configuration (для фоновых задач)
HUEY = {
    "huey_class": "huey.RedisHuey",
    "name": "hr-database-bot",
    "immediate": False,
    "connection": {
        "host": REDIS_HOST,
        "port": REDIS_PORT,
        "db": REDIS_DB,
    },
    "consumer": {
        "workers": 4,
        "worker_type": "thread",
    },
}

# MinIO configuration
MINIO_ENDPOINT = env.str("MINIO_ENDPOINT", default="localhost:9000")
MINIO_ACCESS_KEY = env.str("MINIO_ACCESS_KEY", default="minioadmin")
MINIO_SECRET_KEY = env.str("MINIO_SECRET_KEY", default="minioadmin")
MINIO_BUCKET_NAME = env.str("MINIO_BUCKET_NAME", default="hr-cv-files")
MINIO_USE_SSL = env.bool("MINIO_USE_SSL", default=False)

# Telegram Bot configuration
TELEGRAM_BOT_TOKEN = env.str("TELEGRAM_BOT_TOKEN", default="")

# Domain configuration
DOMAIN = env.str("DOMAIN", default="http://localhost:8000")

# Google Sheets configuration
GOOGLE_SHEETS_CREDENTIALS_FILE = env.str("GOOGLE_SHEETS_CREDENTIALS_FILE", default="")
GOOGLE_SHEETS_SPREADSHEET_ID = env.str("GOOGLE_SHEETS_SPREADSHEET_ID", default="")
