"""
Scrafit — URLs racine
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns

urlpatterns = [
    # ScrafitPay (JWT) — chemins canoniques demandés par le client mobile
    path('api/pay/', include('apps.payments.urls_scrafitpay')),
    # API REST
    path('api/v1/', include([
        path('auth/', include('apps.users.urls_api')),
        path('catalogue/', include('apps.catalogue.urls_api')),
        path('orders/', include('apps.orders.urls_api')),
        path('payments/', include('apps.payments.urls_api')),
        path('prices/', include('apps.prices.urls_api')),
    ])),
]

# URLs avec préfixe de langue (vues HTML)
urlpatterns += i18n_patterns(
    path('admin/', admin.site.urls),
    path('', include('apps.catalogue.urls')),
    path('auth/', include('apps.users.urls')),
    path('commandes/', include('apps.orders.urls')),
    path('paiements/', include('apps.payments.urls')),
    path('prix/', include('apps.prices.urls')),
    prefix_default_language=False,
)

# Médias en dev
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

