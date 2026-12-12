import os
import sys
import tempfile
from pathlib import Path
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(os.path.join(BASE_DIR, '.env'))

def _env_bool(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


DEBUG = _env_bool('DEBUG', True)
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY')
if not SECRET_KEY or not SECRET_KEY.strip():
    if not DEBUG:
        raise ImproperlyConfigured('DJANGO_SECRET_KEY es obligatorio cuando DEBUG=False.')
    SECRET_KEY = 'django-insecure-development-only-key'

_default_allowed_hosts = 'localhost,127.0.0.1' if DEBUG else ''
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv('ALLOWED_HOSTS', _default_allowed_hosts).split(',')
    if host.strip()
]
CSRF_TRUSTED_ORIGINS = [
    origin.strip().rstrip('/')
    for origin in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured('ALLOWED_HOSTS debe configurarse cuando DEBUG=False.')

# Los tests usan un hasher de contraseñas rápido: el PBKDF2 por defecto hace que
# la suite (que crea decenas de usuarios demo) tarde minutos. En producción y
# desarrollo se conserva el hasher seguro por defecto.
if 'test' in sys.argv:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

INSTALLED_APPS = [
    'daphne',
    'channels',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Aplicaciones del dominio SGR
    'sgr_core.apps.SgrCoreConfig',
    'operaciones.apps.OperacionesConfig',
    'portal.apps.PortalConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'portal.api.middleware.BearerSessionAuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'portal.context_processors.sgr_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# ASGI para tiempo real (Django Channels + Daphne) — Clase 11.
ASGI_APPLICATION = 'config.asgi.application'

# CHANNEL_LAYERS — Redis para multi-proceso y escalabilidad horizontal.
# En desarrollo se permite Redis local o memory; producción exige Redis explícito.
# IMPORTANTE: Antes de este cambio usaba InMemoryChannelLayer (único proceso Daphne).
# Al migrar a Redis se necesita reiniciar Daphne con múltiples workers y
# configurar redis-server (o AWS ElastiCache) en el despliegue.
_redis_url = os.getenv('REDIS_URL')
if not _redis_url:
    if not DEBUG:
        raise ImproperlyConfigured('REDIS_URL debe configurarse cuando DEBUG=False.')
    _redis_url = 'redis://127.0.0.1:6379/0'

if _redis_url.strip().lower() == 'memory':
    if not DEBUG:
        raise ImproperlyConfigured('REDIS_URL=memory no está permitido cuando DEBUG=False.')
    # Desarrollo local sin Redis: un solo proceso, sin escalado horizontal.
    CHANNEL_LAYERS = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}
    _login_lockout_cache = {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'sgr-login-lockout',
    }
else:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                'hosts': [_redis_url],
                'symmetric_encryption_keys': [SECRET_KEY[:32]],  # clave de cifrado simétrico opcional; vacía el payload si no se desea
            },
        },
    }
    _login_lockout_cache = {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': _redis_url,
    }

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'sgr-default',
    },
    'login_lockout': _login_lockout_cache,
}

# Base de datos configurable vía variables de entorno (.env).
# Por defecto SQLite; para otro motor basta con definir DB_ENGINE y sus parámetros.
DB_ENGINE = os.getenv('DB_ENGINE', 'django.db.backends.sqlite3')

if not DEBUG and DB_ENGINE != 'django.db.backends.mysql':
    raise ImproperlyConfigured('Producción requiere MariaDB/MySQL (DB_ENGINE=django.db.backends.mysql).')

if DB_ENGINE == 'django.db.backends.sqlite3':
    _db_name = Path(os.getenv('DB_NAME') or 'db.sqlite3')
    DATABASES = {
        'default': {
            'ENGINE': DB_ENGINE,
            'NAME': _db_name if _db_name.is_absolute() else BASE_DIR / _db_name,
        }
    }
else:
    if not DEBUG and not all(os.getenv(name) for name in ('DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST')):
        raise ImproperlyConfigured(
            'DB_NAME, DB_USER, DB_PASSWORD y DB_HOST son obligatorios en producción.'
        )
    DATABASES = {
        'default': {
            'ENGINE': DB_ENGINE,
            'NAME': os.getenv('DB_NAME', ''),
            'USER': os.getenv('DB_USER', ''),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', ''),
            'PORT': os.getenv('DB_PORT', ''),
            # Conjunto de caracteres completo (tildes, eñes, emojis) en MariaDB/MySQL.
            'OPTIONS': {'charset': 'utf8mb4'},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
if 'test' in sys.argv:
    STATIC_ROOT = Path(tempfile.gettempdir()) / 'sgr-staticfiles-test'
    STATIC_ROOT.mkdir(parents=True, exist_ok=True)
else:
    STATIC_ROOT = Path(os.getenv('STATIC_ROOT') or BASE_DIR / 'staticfiles')
STATICFILES_DIRS = []

# Archivos subidos por los usuarios (imagenes y documentos de las atenciones).
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.getenv('MEDIA_ROOT') or BASE_DIR / 'media')
FILE_UPLOAD_PERMISSIONS = 0o600
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o700

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- Email ---------------------------------------------------------------
EMAIL_BACKEND = os.getenv('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True') == 'True'
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', EMAIL_HOST_USER or 'no-reply@sgr.municipalidadla-serena.cl')

# --- Autenticación --------------------------------------------------------
AUTHENTICATION_BACKENDS = [
    'portal.backends.EmailOrUsernameBackend',
    'django.contrib.auth.backends.ModelBackend',
]

# Recuperación de contraseña: vigencia del código en SEGUNDOS y cantidad máxima
# de intentos fallidos antes de invalidarlo. Configurables vía .env.
PASSWORD_RESET_CODE_TTL = int(os.getenv('PASSWORD_RESET_CODE_TTL', '120'))
PASSWORD_RESET_MAX_ATTEMPTS = int(os.getenv('PASSWORD_RESET_MAX_ATTEMPTS', '5'))

# --- Seguridad (cabeceras y cookies) -------------------------------------
# X-Frame-Options lo envía XFrameOptionsMiddleware (DENY por defecto).
# X-Content-Type-Options: nosniff.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = int(os.getenv('SESSION_COOKIE_AGE', '28800' if not DEBUG else '1209600'))
SESSION_COOKIE_SECURE = _env_bool('SESSION_COOKIE_SECURE', not DEBUG)
CSRF_COOKIE_SECURE = _env_bool('CSRF_COOKIE_SECURE', not DEBUG)
SECURE_SSL_REDIRECT = _env_bool('SECURE_SSL_REDIRECT', not DEBUG)
SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '31536000' if not DEBUG else '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
SECURE_HSTS_PRELOAD = _env_bool('SECURE_HSTS_PRELOAD', False)
SECURE_PROXY_SSL_HEADER = (
    ('HTTP_X_FORWARDED_PROTO', 'https')
    if _env_bool('TRUST_X_FORWARDED_PROTO', not DEBUG)
    else None
)
USE_X_FORWARDED_HOST = False

# --- Rutas de autenticación -----------------------------------------------
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'
