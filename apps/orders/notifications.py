import logging
from apps.support.whatsapp import WhatsAppClient
from apps.users.alerts import create_alert, whatsapp_enabled_for
from apps.users.models import Alert

logger = logging.getLogger(__name__)


def notify_sellers_new_order(order):
    from apps.catalogue.models import Product

    items_by_seller = {}
    for item in order.items.all():
        product = Product.objects.filter(id=item.product_id).select_related('seller').first()
        if not product or not product.seller:
            continue
        items_by_seller.setdefault(product.seller, []).append(item)

    client = WhatsAppClient()

    for seller, items in items_by_seller.items():
        total = sum(item.subtotal for item in items)
        create_alert(
            user=seller, alert_type=Alert.AlertType.NEW_ORDER,
            title=f'Nouvelle vente — {order.reference}',
            body=f'{len(items)} article(s), {total:,.0f} FCFA'.replace(',', ' '),
            link_url='/vendeur/',
        )
        if not seller.phone or not whatsapp_enabled_for(seller, Alert.AlertType.NEW_ORDER):
            continue

        lines = [f"🛎️ Nouvelle vente sur Polyraaga !", f"Commande {order.reference}", ""]
        for item in items:
            lines.append(f"• {item.product_name} × {item.quantity} — {item.subtotal:,.0f} FCFA".replace(',', ' '))
        lines.append("")
        lines.append(f"📍 Livrer à : {order.delivery_name}, {order.delivery_street}, {order.delivery_city}")
        lines.append(f"📞 Client : {order.delivery_phone}")

        try:
            result = client.send_message(seller.phone, '\n'.join(lines))
            if result.get('error'):
                logger.error(f"Échec WhatsApp vendeur {seller} pour {order.reference} : {result}")
        except Exception as e:
            logger.error(f"Erreur envoi WhatsApp vendeur {seller} pour {order.reference} : {e}")