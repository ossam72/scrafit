import logging
logger = logging.getLogger(__name__)


def create_alert(user, alert_type, title, body='', link_url=''):
    from apps.users.models import Alert, AlertPreference
    if not user:
        return None
    pref = AlertPreference.objects.filter(user=user, alert_type=alert_type).first()
    if pref and not pref.in_app_enabled:
        return None
    try:
        return Alert.objects.create(recipient=user, alert_type=alert_type, title=title, body=body, link_url=link_url)
    except Exception as e:
        logger.error(f"Erreur création alerte ({alert_type}) pour {user} : {e}")
        return None


def whatsapp_enabled_for(user, alert_type):
    from apps.users.models import AlertPreference
    pref = AlertPreference.objects.filter(user=user, alert_type=alert_type).first()
    return not pref or pref.whatsapp_enabled