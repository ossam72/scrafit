"""
Scrafit — URLs racine
"""

from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static


# =====================================================
# API REST + WEBHOOKS
# =====================================================

urlpatterns = [
    # ScrafitPay (JWT)
    path('api/pay/', include('apps.payments.urls_scrafitpay')),

    # API REST v1
    path(
        "api/v1/",
        include([
            path("auth/", include("apps.users.urls_api")),
            path("catalogue/", include("apps.catalogue.urls_api")),
            path("orders/", include("apps.orders.urls_api")),
            path("payments/", include("apps.payments.urls_api")),
            path("prices/", include("apps.prices.urls_api")),
            path("support/", include("apps.support.api.urls")),
            path('crm/', include('apps.crm.urls')),
            # ❌ Retirez 'analytics/' d'ici si vous voulez l'URL web classique
        ]),
    ),

    # ✅ Placez 'analytics/' ici pour qu'il soit directement à la racine /analytics/
    path('analytics/', include('apps.analytics.urls')),

    # Webhook WhatsApp Business (Meta Cloud API)
    path(
        "webhook/",
        include("apps.support.urls"),
    ),
]


# =====================================================
# INTERFACE WEB
# =====================================================

urlpatterns += i18n_patterns(

    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "",
        include("apps.catalogue.urls"),
    ),

    path(
        "auth/",
        include("apps.users.urls"),
    ),

    path(
        "commandes/",
        include("apps.orders.urls"),
    ),

    path(
        "paiements/",
        include("apps.payments.urls"),
    ),

    path(
        "prix/",
        include("apps.prices.urls"),
    ),

    prefix_default_language=False,

)


# =====================================================
# MÉDIAS WHATSAPP — route dédiée avec CORS + Content-Type fiable
# =====================================================

from apps.support.views.media import serve_whatsapp_media

urlpatterns += [
    path(
        "media/whatsapp/<str:filename>",
        serve_whatsapp_media,
    ),
]


# =====================================================
# FICHIERS MEDIA (Développement) — reste (autres médias, ex: catalogue)
# =====================================================

if settings.DEBUG:

    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )