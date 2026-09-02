from django import template
from django.utils import timezone

register = template.Library()


@register.simple_tag
def get_banners(slot):
    """
    Retourne les bannières actives pour un emplacement donné, peu importe
    son nom — c'est ce qui donne la liberté totale de placement : n'importe
    quel template peut appeler {% get_banners 'mon_emplacement' as x %}.
    """
    from apps.catalogue.models import Banner

    now = timezone.now()
    return list(
        Banner.objects.filter(placement=slot, is_active=True)
        .exclude(starts_at__gt=now)
        .exclude(ends_at__lt=now)
        .order_by('order', '-created_at')
    )