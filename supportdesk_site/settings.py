import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
SECRET_KEY = os.environ.get('SUPPORTDESK_SECRET_KEY', 'django-insecure-local-supportdesk-change-me')
DEBUG = os.environ.get('SUPPORTDESK_DEBUG', '1') == '1'


def _hostname(value):
    value = value.strip()
    if not value:
        return ''
    return value.split('://', 1)[-1].split('/', 1)[0].split(':', 1)[0]


configured_hosts = [_hostname(host) for host in os.environ.get('SUPPORTDESK_HOSTS', '127.0.0.1,localhost').split(',')]
vercel_hosts = [_hostname(os.environ.get(name, '')) for name in ('VERCEL_URL', 'VERCEL_PROJECT_PRODUCTION_URL')]
ALLOWED_HOSTS = [host for host in configured_hosts + vercel_hosts if host]
CSRF_TRUSTED_ORIGINS = [f'https://{host}' for host in vercel_hosts if host]

INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles', 'supportdesk']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'whitenoise.middleware.WhiteNoiseMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware', 'supportdesk.middleware.PasswordChangeRequiredMiddleware', 'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'supportdesk_site.urls'
WSGI_APPLICATION = 'supportdesk_site.wsgi.application'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [PROJECT_DIR / 'templates'], 'APP_DIRS': True, 'OPTIONS': {'context_processors': ['django.template.context_processors.request', 'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages']}}]
database_url = next((os.environ.get(name, '').strip() for name in ('SUPPORTDESK_DATABASE_URL', 'SUPPORTDESK_DATABASE_URL_UNPOOLED', 'DATABASE_URL', 'POSTGRES_URL', 'POSTGRES_URL_NON_POOLING', 'POSTGRES_PRISMA_URL', 'POSTGRES_URL_NO_SSL', 'NEON_DATABASE_URL') if os.environ.get(name, '').strip()), '')
postgres_host = os.environ.get('PGHOST') or os.environ.get('POSTGRES_HOST')
postgres_database = os.environ.get('PGDATABASE') or os.environ.get('POSTGRES_DATABASE')
postgres_user = os.environ.get('PGUSER') or os.environ.get('POSTGRES_USER')
postgres_password = os.environ.get('PGPASSWORD') or os.environ.get('POSTGRES_PASSWORD')
postgres_port = os.environ.get('PGPORT') or os.environ.get('POSTGRES_PORT') or '5432'
if database_url.startswith(('postgres://', 'postgresql://')):
    database_parts = urlsplit(database_url)
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': unquote(database_parts.path.lstrip('/')),
        'USER': unquote(database_parts.username or ''),
        'PASSWORD': unquote(database_parts.password or ''),
        'HOST': database_parts.hostname or '',
        'PORT': str(database_parts.port or ''),
        'OPTIONS': {'sslmode': 'require'},
    }}
elif postgres_host and postgres_database:
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': postgres_database,
        'USER': postgres_user or '',
        'PASSWORD': postgres_password or '',
        'HOST': postgres_host,
        'PORT': postgres_port,
        'OPTIONS': {'sslmode': 'require'},
    }}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': os.environ.get('SUPPORTDESK_DB', PROJECT_DIR / 'supportdesk.sqlite3'), 'OPTIONS': {'timeout': 20, 'transaction_mode': 'IMMEDIATE'}}}
AUTH_PASSWORD_VALIDATORS = [{'NAME': 'django.contrib.auth.password_validation.' + name} for name in ('UserAttributeSimilarityValidator', 'MinimumLengthValidator', 'CommonPasswordValidator', 'NumericPasswordValidator')]
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
USE_TZ = True
TIME_ZONE = 'UTC'
STATIC_URL = '/static/'
STATIC_ROOT = PROJECT_DIR / 'collected-static'
STATICFILES_DIRS = [PROJECT_DIR / 'static']
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
MEDIA_URL = '/media/'
MEDIA_ROOT = PROJECT_DIR / 'media'
LOGIN_URL = '/supportdesk/login/'
LOGOUT_REDIRECT_URL = '/supportdesk/'
DATA_UPLOAD_MAX_MEMORY_SIZE = 2_000_000
FILE_UPLOAD_MAX_MEMORY_SIZE = 1_000_000
SUPPORTDESK_EMAIL_NOTIFICATIONS = os.environ.get('SUPPORTDESK_EMAIL_NOTIFICATIONS', '0') == '1'
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'supportdesk@example.com')
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG