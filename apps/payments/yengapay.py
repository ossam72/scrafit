"""
Polyraaga — Service Yenga Pay
Initier, vérifier et gérer les paiements via Yenga Pay API
"""
import uuid
import requests
from django.conf import settings


BASE_URL = settings.YENGAPAY_BASE_URL
ORG_ID   = settings.YENGAPAY_ORG_ID
PROJ_ID  = settings.YENGAPAY_PROJECT_ID
API_KEY  = settings.YENGAPAY_API_KEY

HEADERS = {
    'x-api-key':    API_KEY,
    'Content-Type': 'application/json',
}


def initiate_payment(order, request):
    """
    Crée un PaymentIntent Yenga Pay pour une commande.
    Retourne (checkout_url, payment_intent_id, reference) ou lève une exception.
    """
    from apps.catalogue.models import Product

    reference = f"ORDER-{order.id}-{uuid.uuid4().hex[:6].upper()}"
    articles = []

    for item in order.items.all():
        img_url = None
        # On va chercher le produit réel via product_id pour récupérer l'image et la description,
        # car OrderItem ne stocke qu'un snapshot (nom, sku, prix) et pas de FK directe.
        product = Product.objects.filter(pk=item.product_id).first()

        description = ''
        if product:
            description = (product.description or '')[:200]
            if product.main_image:
                try:
                    img_url = request.build_absolute_uri(product.main_image.image.url)
                except Exception:
                    pass

        articles.append({
            'title':       item.product_name[:100],
            'description': description,
            'price':       int(item.unit_price),
            **(({'pictures': [img_url]} if img_url else {})),
        })

    payload = {
        'paymentAmount': int(order.total),
        'reference':     reference,
        'articles':      articles,
    }

    url = f"{BASE_URL}/groups/{ORG_ID}/payment-intent/{PROJ_ID}"
    try:
        resp = requests.post(url, json=payload, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        raise YengaPayError(f"Erreur réseau Yenga Pay : {e}")

    checkout_url = data.get('checkoutPageUrlWithPaymentToken')
    intent_id    = data.get('id')
    if not checkout_url:
        raise YengaPayError("Yenga Pay n'a pas retourné d'URL de paiement.")

    return {
        'checkout_url':      checkout_url,
        'payment_intent_id': intent_id,
        'reference':         reference,
    }


def verify_payment(reference):
    """
    Vérifie le statut d'un paiement via sa référence.
    Retourne le dict JSON de Yenga Pay.
    """
    url = (
        f"{BASE_URL}/groups/{ORG_ID}/merchant-payment"
        f"/project/{PROJ_ID}/payment/{reference}"
    )
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as e:
        raise YengaPayError(f"Erreur vérification Yenga Pay : {e}")


def verify_intent(intent_id):
    """
    Vérifie le statut d'un PaymentIntent.
    """
    url = (
        f"{BASE_URL}/groups/{ORG_ID}/payment-intent"
        f"/project/{PROJ_ID}/intent/{intent_id}"
    )
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as e:
        raise YengaPayError(f"Erreur vérification intent : {e}")


class YengaPayError(Exception):
    pass