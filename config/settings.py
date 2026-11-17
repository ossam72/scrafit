"""
Scrafit — Settings Django
Plateforme e-commerce africaine | Université Virtuelle du Burkina Faso
Licence 3 MI | Année 2025-2026
"""

import environ
import os
from pathlib import Path
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, True),
ALLOWED_HOSTS=(list, ['localhost', '127.0.0.1', 'phillis-fussbudgety-jaclyn.ngrok-free.dev', 'polyraaga.onrender.com', '.onrender.com']))
environ.Env.read_env(BASE_DIR / '.env')

# ─── Sécurité ────────────────────────────────────────────────
SECRET_KEY = env('SECRET_KEY', default='scrafit-dev-secret-key-change-in-prod')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env('ALLOWED_HOSTS')

CSRF_TRUSTED_ORIGINS = [
    f"https://{host}" for host in ALLOWED_HOSTS if host not in ('localhost', '127.0.0.1')
] + [
    "https://polyraaga-dashboard.bangreossam492.workers.dev",
    "https://web.scrafit.workers.dev",
    "https://scrafit.workers.dev",
]

# ─── Applications ────────────────────────────────────────────
DJANGO_APPS = [
    'jazzmin',                        # Admin enrichi (doit être AVANT django.contrib.admin)
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'django.contrib.postgres',
]

THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'parler',
    'django_celery_beat',
    'django_celery_results',
    'import_export',
        'django_vite',
]

LOCAL_APPS = [
    'apps.users',
    'apps.catalogue',
    'apps.orders',
    'apps.payments',
    'apps.prices',
    'apps.support',
    'apps.crm',
    'apps.analytics',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ─── Middleware ───────────────────────────────────────────────
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',      # fichiers statiques prod
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',       # i18n
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
       'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'apps.analytics.middleware.ActivityTrackingMiddleware',
]


ROOT_URLCONF = 'config.urls'

# ─── Templates ───────────────────────────────────────────────
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                                'apps.catalogue.context_processors.cart_processor',
                'apps.catalogue.context_processors.header_categories_processor',
                                'apps.catalogue.context_processors.location_processor',
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.i18n',
                'apps.catalogue.context_processors.cart_processor',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# ─── Base de données ─────────────────────────────────────────
DATABASES = {
    'default': env.db('DATABASE_URL', default='sqlite:///scrafit_dev.db')
}

# ─── Auth personnalisé ────────────────────────────────────────
AUTH_USER_MODEL = 'users.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = '/auth/connexion/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# ─── Internationalisation ────────────────────────────────────
LANGUAGE_CODE = 'fr'
TIME_ZONE = 'Africa/Ouagadougou'
USE_I18N = True
USE_TZ = True

LANGUAGES = [
    ('fr', 'Français'),
]

LOCALE_PATHS = [BASE_DIR / 'locale']

# ─── Fichiers statiques & Médias ─────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# ─── Django-Vite (HAT stack : HTMX + Alpine + Tailwind) ──────
DJANGO_VITE = {
    "default": {
        "dev_mode": DEBUG,
        "manifest_path": BASE_DIR / "static" / "dist" / ".vite" / "manifest.json",
        "static_url_prefix": "dist",
    }
}

STORAGES = {
    "default": {
        "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ─── Cache Redis ─────────────────────────────────────────────
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'scrafit_cache',
    }
}
SESSION_ENGINE = 'django.contrib.sessions.backends.db'

SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_CACHE_ALIAS = 'default'

# ─── Celery ──────────────────────────────────────────────────
CELERY_BROKER_URL = env('REDIS_URL', default='redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = 'django-db'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Africa/Ouagadougou'
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'

# ─── DRF ─────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],

    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],

    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],

    "DEFAULT_PAGINATION_CLASS":
        "rest_framework.pagination.PageNumberPagination",

    "PAGE_SIZE": 20,
}

# ─── CORS ────────────────────────────────────────────────────
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://polyraaga.onrender.com",
    "http://localhost:5173",
    "https://polyraaga-dashboard.bangreossam492.workers.dev",
    "https://web.scrafit.workers.dev",
    "https://scrafit.workers.dev",
]
CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^https://.*\.workers\.dev$",
    r"^https://.*\.pages\.dev$",
    r"^http://localhost:[0-9]+$",
    r"^http://127\.0\.0\.1:[0-9]+$",
]
CORS_ALLOW_CREDENTIALS = True

# ─── Email ───────────────────────────────────────────────────
EMAIL_BACKEND = env('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', default='')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = 'Scrafit <noreply@scrafit.bf>'

# ─── Paiements ───────────────────────────────────────────────
# Interrupteur unique : passe à True dès que le registre de commerce est prêt
# et que l'API CinetPay/YengaPay est approuvée (KYC). Tant que c'est False,
# seul le paiement à la livraison (COD) est proposé aux clients — honnête,
# zéro API requise, zéro risque en attendant.
PAYMENT_GATEWAYS_LIVE = env.bool('PAYMENT_GATEWAYS_LIVE', default=False)
CINETPAY_API_KEY = env('CINETPAY_API_KEY', default='')
CINETPAY_SITE_ID = env('CINETPAY_SITE_ID', default='')
ORANGE_MONEY_CLIENT_ID = env('ORANGE_MONEY_CLIENT_ID', default='')
ORANGE_MONEY_CLIENT_SECRET = env('ORANGE_MONEY_CLIENT_SECRET', default='')
ORANGE_MONEY_MERCHANT_NUMBER = os.getenv("ORANGE_MONEY_MERCHANT_NUMBER", "65119587")
COD_COMMISSION_FCFA = 200
WAVE_API_KEY = env('WAVE_API_KEY', default='')
FRONTEND_URL = env('FRONTEND_URL', default='http://localhost:8000')

# ─── Jazzmin Admin UI ────────────────────────────────────────
JAZZMIN_SETTINGS = {
    'site_title': 'Scrafit Admin',
    'site_header': 'Scrafit',
    'site_brand': 'Scrafit',
    'welcome_sign': 'Bienvenue sur Scrafit — Plateforme africaine',
    'copyright': 'Scrafit © 2025',
    'search_model': ['auth.User', 'catalogue.Product'],
    'topmenu_links': [
        {'name': 'Voir le site', 'url': '/', 'new_window': True},
        {'name': '📊 Revenus', 'url': '/analytics/revenus/', 'new_window': False},
        {'name': '⚡ Temps Réel', 'url': '/analytics/temps-reel/', 'new_window': False},
        {'name': '🏪 Vendeur', 'url': '/vendeur/', 'new_window': False},
        {'model': 'auth.User'},
    ],
    'show_sidebar': True,
    'navigation_expanded': True,
    'icons': {
        'auth': 'fas fa-users-cog',
        'users.user': 'fas fa-user',
        'catalogue.product': 'fas fa-box',
        'catalogue.category': 'fas fa-tags',
        'orders.order': 'fas fa-shopping-cart',
        'payments.payment': 'fas fa-money-bill-wave',
        'payments.wallet': 'fas fa-wallet',
        'payments.wallettransaction': 'fas fa-exchange-alt',
        'payments.escrow': 'fas fa-hand-holding-usd',
        'prices.pricerecord': 'fas fa-chart-line',
        'prices.marketsource': 'fas fa-store',
    },
    'default_icon_parents': 'fas fa-chevron-circle-right',
    'default_icon_children': 'fas fa-circle',
    'related_modal_active': True,
    'language_chooser': False,
}

YENGAPAY_API_KEY       = os.environ.get('YENGAPAY_API_KEY', '')
YENGAPAY_BASE_URL      = os.environ.get('YENGAPAY_BASE_URL', 'https://api.yengapay.com/api/v1')
YENGAPAY_ORG_ID        = os.environ.get('YENGAPAY_ORGANIZATION_ID', '')
YENGAPAY_PROJECT_ID    = os.environ.get('YENGAPAY_PROJECT_ID', '')


# ─── Taux de conversion ─────────────────────────────────────
# Taux de conversion FCFA -> USD pour la démo (1 USD ≈ 655 FCFA, taux fixe simplifié)
FCFA_TO_USD_RATE = 655

# Taux de conversion FCFA -> EUR pour la démo (1 EUR ≈ 655 FCFA, taux fixe simplifié)
FCFA_TO_EUR_RATE = 655




STRIPE_PUBLIC_KEY      = config('STRIPE_PUBLIC_KEY', default='')
STRIPE_SECRET_KEY      = config('STRIPE_SECRET_KEY', default='')
STRIPE_WEBHOOK_SECRET  = config('STRIPE_WEBHOOK_SECRET', default='')

# URL de base du site (pour les redirections Stripe)
SITE_URL = config('SITE_URL', default='http://localhost:8000')



# ==================================================
# WHATSAPP BUSINESS CLOUD API - META
# ==================================================

WHATSAPP_ACCESS_TOKEN = os.getenv(
    "WHATSAPP_ACCESS_TOKEN",
    ""
)

WHATSAPP_PHONE_NUMBER_ID = os.getenv(
    "WHATSAPP_PHONE_NUMBER_ID",
    ""
)

WHATSAPP_VERIFY_TOKEN = os.getenv(
    "WHATSAPP_VERIFY_TOKEN",
    "polyraaga_verify_token"
)

WHATSAPP_API_VERSION = "v20.0"

WHATSAPP_TIMEOUT = 15
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}


# ==================================================
# TYPES MIME — correctif lecture médias WhatsApp
# ==================================================

import mimetypes

mimetypes.add_type("audio/ogg", ".ogg")
mimetypes.add_type("audio/ogg", ".oga")
mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("image/jpeg", ".jpg")
mimetypes.add_type("image/png", ".png")
mimetypes.add_type("application/pdf", ".pdf")

CLOUDINARY_STORAGE = {
    'CLOUD_NAME': config('CLOUDINARY_CLOUD_NAME', default=''),
    'API_KEY': config('CLOUDINARY_API_KEY', default=''),
    'API_SECRET': config('CLOUDINARY_API_SECRET', default=''),
}

