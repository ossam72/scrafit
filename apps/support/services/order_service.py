"""
Prise de commande réelle par WhatsApp — même principe que Vendease :
extraction progressive des infos (nom, téléphone, adresse), récapitulatif
à valider, puis création d'une vraie commande (protégée par le même
système d'escrow/COD que le reste de Polyraaga).
"""
import json
import re

from apps.support.models import WhatsAppMessage
from apps.support.services.groq_service import groq_service

REQUIRED_FIELDS = ['name', 'phone', 'address', 'product_name', 'quantity']

EXTRACTION_PROMPT = """Tu extrais des informations de commande depuis un message WhatsApp en français.
Réponds UNIQUEMENT avec un objet JSON, rien d'autre, sous cette forme exacte :
{"name": "...", "phone": "...", "address": "...", "product_name": "...", "quantity": 1}
Si une information n'est pas présente dans le message, mets la valeur null pour ce champ.
Ne devine jamais une information absente."""


class OrderService:

    def process(self, message, session=None):
        if not session:
            return {'type': 'ORDER', 'message': self._ask_missing([], {})}

        pending = session.pending_order or {}

        extracted = self._extract(message.content if hasattr(message, 'content') else str(message))
        for field, value in extracted.items():
            if value:
                pending[field] = value

        session.pending_order = pending
        session.save(update_fields=['pending_order'])

        missing = [f for f in REQUIRED_FIELDS if not pending.get(f)]

        if missing:
            return {'type': 'ORDER', 'message': self._ask_missing(missing, pending)}

        # ── Toutes les infos sont là → on crée la vraie commande ──
        order = self._create_order(session, pending)
        if not order:
            return {
                'type': 'ORDER_ERROR',
                'message': "Désolé, je n'ai pas trouvé ce produit exactement. Peux-tu préciser son nom ou m'envoyer sa fiche produit ?",
            }

        session.pending_order = {}
        session.save(update_fields=['pending_order'])

        return {
            'type': 'ORDER_CONFIRMED',
            'order_id': str(order.id),
            'message': self._build_recap(order),
        }

    def _extract(self, text):
        raw = groq_service.generate_reply(EXTRACTION_PROMPT, [], text)
        if not raw:
            return {}
        try:
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            return json.loads(match.group(0)) if match else {}
        except (json.JSONDecodeError, AttributeError):
            return {}

    def _ask_missing(self, missing, pending):
        labels = {
            'name': 'ton nom', 'phone': 'ton numéro', 'address': 'ton adresse de livraison',
            'product_name': 'le produit souhaité', 'quantity': 'la quantité',
        }
        if not missing:
            missing = list(REQUIRED_FIELDS)

        have = [f"✓ {labels[f]}: {pending[f]}" for f in REQUIRED_FIELDS if pending.get(f)]
        need = [labels[f] for f in missing]

        lines = []
        if have:
            lines.append('\n'.join(have))
            lines.append('')
        lines.append("Il me manque encore : " + ', '.join(need))
        return '\n'.join(lines)

    def _create_order(self, session, pending):
        from apps.catalogue.models import Product
        from apps.orders.models import Order, OrderItem
        from apps.orders.views import _calculate_delivery_fee

        product = Product.objects.filter(
            name__icontains=pending['product_name'], status='active'
        ).first()
        if not product:
            return None

        try:
            quantity = max(1, int(pending.get('quantity') or 1))
        except (ValueError, TypeError):
            quantity = 1

        city = 'Ouagadougou'
        delivery_fee = _calculate_delivery_fee(city)
        subtotal = product.price * quantity

        order = Order.objects.create(
            user=session.customer,
            delivery_name=pending['name'],
            delivery_phone=pending['phone'],
            delivery_street=pending['address'],
            delivery_city=city,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total=subtotal + delivery_fee,
            status='confirmed',
            notes=f'Commande via WhatsApp — session {session.id}',
        )
        OrderItem.objects.create(
            order=order,
            product_id=product.id,
            product_name=product.name,
            product_sku=getattr(product, 'sku', ''),
            unit_price=product.price,
            quantity=quantity,
        )

        from apps.orders.notifications import notify_sellers_new_order
        notify_sellers_new_order(order)

        from apps.analytics.middleware import log_event
        from apps.analytics.models import ActivityEvent
        log_event(
            type('FakeRequest', (), {'user': type('U', (), {'is_authenticated': False})(), 'session': type('S', (), {'session_key': None})(), 'path': '/whatsapp/'})(),
            ActivityEvent.EventType.PURCHASE,
            metadata={'order_id': str(order.id), 'total': float(order.total), 'source': 'whatsapp'},
        )

        return order

    def _build_recap(self, order):
        items = order.items.all()
        lines = [f"✅ Commande {order.reference} confirmée !\n"]
        for item in items:
            lines.append(f"• {item.product_name} × {item.quantity} — {item.subtotal:,.0f} FCFA".replace(',', ' '))
        lines.append("")
        lines.append(f"Sous-total : {order.subtotal:,.0f} FCFA".replace(',', ' '))
        lines.append(f"Livraison : {order.delivery_fee:,.0f} FCFA".replace(',', ' '))
        lines.append(f"Total : {order.total:,.0f} FCFA".replace(',', ' '))
        lines.append("")
        lines.append(f"📍 Livraison : {order.delivery_street}, {order.delivery_city}")
        lines.append("💵 Paiement à la livraison — tu payes uniquement à la réception.")
        return '\n'.join(lines)