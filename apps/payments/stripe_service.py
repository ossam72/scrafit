"""
Polyraaga — Service Stripe (mode démo)
Crée une session Stripe Checkout pour une commande.
"""
import stripe
from django.conf import settings
from django.urls import reverse

stripe.api_key = settings.STRIPE_SECRET_KEY


class StripeError(Exception):
    pass


def fcfa_to_eur_cents(amount_fcfa):
    """Convertit un montant FCFA en centimes d'euro pour Stripe."""
    eur = amount_fcfa / settings.FCFA_TO_EUR_RATE
    return max(int(round(eur * 100)), 50)  # Stripe exige un minimum (~0.50€)


def create_checkout_session(order, request):
    """
    Crée une session Stripe Checkout pour la commande donnée.
    Retourne l'URL de paiement Stripe vers laquelle rediriger l'utilisateur.
    """
    line_items = []

    for item in order.items.all():
        line_items.append({
            'price_data': {
                'currency': 'eur',
                'product_data': {
                    'name': item.product_name[:120],
                },
                'unit_amount': fcfa_to_eur_cents(item.unit_price),
            },
            'quantity': item.quantity,
        })

    success_url = request.build_absolute_uri(
        reverse('payments:success', kwargs={'order_id': order.id})
    ) + '?session_id={CHECKOUT_SESSION_ID}'
    cancel_url = request.build_absolute_uri(
        reverse('payments:cancel', kwargs={'order_id': order.id})
    )

    try:
        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=line_items,
            mode='payment',
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={'order_id': str(order.id), 'order_reference': order.reference},
        )
    except stripe.error.StripeError as e:
        raise StripeError(f"Erreur Stripe : {e.user_message or str(e)}")

    return session.url