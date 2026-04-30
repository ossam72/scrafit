"""
Scrafit — Tâches Celery
Scraping automatique des prix + calcul des tendances + envoi d'alertes
"""

from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def scrape_market_prices(self, market_id):
    """Scrape les prix d'un marché donné."""
    from apps.prices.models import MarketSource
    from apps.prices.scrapers import ScrafitScraper

    try:
        market = MarketSource.objects.get(id=market_id, is_active=True)
        scraper = ScrafitScraper(market)
        count = scraper.run()
        market.last_scraped = timezone.now()
        market.save(update_fields=['last_scraped'])
        logger.info(f"Scrafit scraper: {count} prix relevés pour {market.name}")
        return {'market': market.name, 'records': count}
    except MarketSource.DoesNotExist:
        logger.error(f"Marché {market_id} introuvable")
    except Exception as exc:
        logger.error(f"Erreur scraping {market_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task
def scrape_all_active_markets():
    """Lance le scraping de tous les marchés actifs (planifié par Celery Beat)."""
    from apps.prices.models import MarketSource

    markets = MarketSource.objects.filter(is_active=True, url__isnull=False).exclude(url='')
    for market in markets:
        should_scrape = (
            market.last_scraped is None or
            timezone.now() - market.last_scraped >= timedelta(hours=market.scrape_interval_hours)
        )
        if should_scrape:
            scrape_market_prices.delay(market.id)

    logger.info(f"Scrafit: {markets.count()} marchés vérifiés pour scraping")
    return markets.count()


@shared_task
def compute_price_trends():
    """Calcule les agrégats quotidiens/hebdomadaires/mensuels (toutes les nuits à 2h)."""
    from apps.prices.models import PriceRecord, PriceTrend, MarketSource
    from apps.catalogue.models import Product
    from django.db.models import Avg, Min, Max, Count

    today = timezone.now().date()
    computed = 0

    for product in Product.objects.filter(status='active'):
        for market in MarketSource.objects.filter(is_active=True):
            # Quotidien
            day_records = PriceRecord.objects.filter(
                product=product, market=market,
                recorded_at__date=today
            )
            if day_records.exists():
                agg = day_records.aggregate(
                    avg=Avg('price'), mn=Min('price'), mx=Max('price'), cnt=Count('id')
                )
                PriceTrend.objects.update_or_create(
                    product=product, market=market, period='daily', period_date=today,
                    defaults={
                        'avg_price': round(agg['avg']),
                        'min_price': agg['mn'],
                        'max_price': agg['mx'],
                        'record_count': agg['cnt'],
                    }
                )
                computed += 1

    logger.info(f"Scrafit: {computed} tendances calculées")
    return computed


@shared_task
def check_price_alerts():
    """Vérifie et déclenche les alertes prix utilisateurs."""
    from apps.prices.models import PriceAlert, PriceRecord

    alerts = PriceAlert.objects.filter(is_active=True).select_related('product', 'user', 'market')
    triggered = 0

    for alert in alerts:
        latest = PriceRecord.latest_price(alert.product, alert.market)
        if not latest:
            continue

        current_price = float(latest.price)
        should_trigger = False

        if alert.alert_type == 'below' and alert.threshold_price:
            should_trigger = current_price <= float(alert.threshold_price)
        elif alert.alert_type == 'above' and alert.threshold_price:
            should_trigger = current_price >= float(alert.threshold_price)
        elif alert.alert_type == 'change_pct' and alert.threshold_pct:
            variation = PriceRecord.price_variation(alert.product, days=7)
            should_trigger = variation and abs(variation) >= float(alert.threshold_pct)

        if should_trigger:
            send_price_alert_notification.delay(alert.id, current_price)
            triggered += 1

    logger.info(f"Scrafit alertes: {triggered} alertes déclenchées")
    return triggered


@shared_task
def send_price_alert_notification(alert_id, current_price):
    """Envoie la notification d'alerte (email/SMS/WhatsApp)."""
    from apps.prices.models import PriceAlert

    try:
        alert = PriceAlert.objects.select_related('user', 'product').get(id=alert_id)

        if alert.notify_via == 'email':
            from django.core.mail import send_mail
            send_mail(
                subject=f'Scrafit — Alerte prix : {alert.product.name}',
                message=(
                    f"Bonjour {alert.user.get_full_name() or alert.user.username},\n\n"
                    f"Le prix de {alert.product.name} est maintenant {int(current_price):,} FCFA.\n\n"
                    f"Votre alerte : {alert.get_alert_type_display()}\n\n"
                    f"Voir le produit : {alert.product.get_absolute_url()}\n\n"
                    f"— L'équipe Scrafit"
                ),
                from_email='alertes@scrafit.bf',
                recipient_list=[alert.user.email],
                fail_silently=True,
            )

        alert.last_triggered = timezone.now()
        alert.save(update_fields=['last_triggered'])
        logger.info(f"Alerte envoyée à {alert.user} pour {alert.product.name}")

    except PriceAlert.DoesNotExist:
        logger.error(f"Alerte {alert_id} introuvable")
