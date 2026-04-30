from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import PriceRecord

@receiver(post_save, sender=PriceRecord)
def trigger_alert_check(sender, instance, created, **kwargs):
    if created:
        from apps.prices.tasks import check_price_alerts
        check_price_alerts.apply_async(countdown=5)
