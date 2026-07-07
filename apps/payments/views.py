<<<<<<< HEAD
import stripe
=======
"""
Scrafit — Vues Paiements
Intégration CinetPay (Orange Money, Moov, Wave, Carte) et ScrafitPay wallet
"""

>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
<<<<<<< HEAD
from django.http import HttpResponse
=======
from django.utils import timezone
import requests, json
from decimal import Decimal
from .models import Payment
>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36
from apps.orders.models import Order
from apps.catalogue.models import ServiceZone


def get_service_zone_for_location(lat, lng):
    """Trouve la zone de service pour une position géographique."""
    zones = ServiceZone.objects.filter(is_active=True)
    for zone in zones:
        if zone.is_point_in_zone(lat, lng):
            return zone
    return None


def check_service_availability(request):
    """Vérifie la disponibilité du service pour la localisation de l'utilisateur."""
    # Récupérer la géolocalisation depuis la session ou les préférences utilisateur
    user_lat = request.session.get('user_latitude')
    user_lng = request.session.get('user_longitude')

    # Si pas en session, essayer depuis le profil utilisateur
    if not user_lat and request.user.is_authenticated:
        if hasattr(request.user, 'latitude') and request.user.latitude:
            user_lat = request.user.latitude
            user_lng = request.user.longitude

    if user_lat and user_lng:
        zone = get_service_zone_for_location(user_lat, user_lng)
        if zone:
            return {
                'zone': zone,
                'available': zone.service_available(),
                'payment_allowed': zone.payment_allowed,
                'message': None
            }

    # Zone par défaut (Ouagadougou) si pas de géolocalisation
    default_zone = ServiceZone.objects.filter(
        city='Ouagadougou',
        is_active=True,
        status=ServiceZone.Status.APPROVED
    ).first()

    if default_zone:
        return {
            'zone': default_zone,
            'available': True,
            'payment_allowed': True,
            'message': 'Zone par défaut (Ouagadougou)'
        }

    # Pas de zone trouvée
    return {
        'zone': None,
        'available': False,
        'payment_allowed': True,  # Paiement toujours autorisé
        'message': 'Service bientôt disponible dans votre zone'
    }

stripe.api_key = settings.STRIPE_SECRET_KEY


@login_required
def payment_page(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
<<<<<<< HEAD

    if order.status in ('delivered', 'cancelled'):
        messages.info(request, 'Cette commande ne peut plus être payée.')
        return redirect('orders:detail', pk=order_id)
=======
    payment_methods = Payment.Method.choices

    # Vérifier la disponibilité du service
    service_check = check_service_availability(request)

    context = {
        'order': order,
        'payment_methods': payment_methods,
        'service_zone': service_check['zone'],
        'service_available': service_check['available'],
        'payment_allowed': service_check['payment_allowed'],
        'zone_message': service_check['message']
    }
>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36

    if request.method == 'POST':
        method = request.POST.get('method', 'stripe')

        # ── Cash à la livraison ─────────────────────────────────────
        if method == 'cash':
            order.status = 'confirmed'
            order.save(update_fields=['status'])
            messages.success(request, 'Commande confirmée ! Vous paierez à la réception.')
            return redirect('payments:success', order_id=order.pk)

<<<<<<< HEAD
        # ── Stripe Checkout ─────────────────────────────────────────
        if method == 'stripe':
            try:
                line_items = []
                for item in order.items.all():
                    line_items.append({
                        'price_data': {
                            'currency':    'xof',
                            'unit_amount': int(item.unit_price),
                            'product_data': {
                                'name': item.product_name,
                            },
                        },
                        'quantity': item.quantity,
                    })

                if order.delivery_fee:
                    line_items.append({
                        'price_data': {
                            'currency':    'xof',
                            'unit_amount': int(order.delivery_fee),
                            'product_data': {'name': 'Frais de livraison'},
                        },
                        'quantity': 1,
                    })
=======
        # ScrafitPay wallet payment
        if method == 'scrafit_wallet':
            try:
                wallet = get_or_create_wallet(request.user)
                if wallet.balance >= order.total:
                    # Get the seller from the first order item's product
                    from apps.catalogue.models import Product
                    first_item = order.items.first()
                    seller_id = None
                    if first_item:
                        product = Product.objects.filter(id=first_item.product_id).first()
                        if product:
                            seller_id = product.seller_id
                    
                    if seller_id:
                        create_escrow_hold(
                            buyer=request.user,
                            seller_id=seller_id,
                            amount=Decimal(str(order.total)),
                            external_reference=f'ORDER-{order.id}',
                        )
                    order.status = 'confirmed'
                    order.save(update_fields=['status'])
                    payment.status = 'completed'
                    payment.completed_at = timezone.now()
                    payment.save()
                    messages.success(request, 'Paiement ScrafitPay réussi !')
                    return redirect('payments:success', order_id=order.id)
                else:
                    messages.error(request, 'Solde insuffisant dans le portefeuille ScrafitPay.')
            except Exception as e:
                messages.error(request, f"Erreur ScrafitPay : {str(e)}")

        # CinetPay — Orange Money, Moov, Wave, Carte
        cinetpay_response = _initiate_cinetpay(payment, request)
        if cinetpay_response.get('code') == '201':
            return redirect(cinetpay_response['data']['payment_url'])
        else:
            payment.status = 'failed'
            payment.failure_reason = cinetpay_response.get('message', 'Erreur inconnue')
            payment.save()
            messages.error(request, f"Échec du paiement : {payment.failure_reason}")

    # Ajouter des messages informatifs sur la zone de service
    if not service_check['available'] and service_check['zone']:
        if service_check['zone'].status == ServiceZone.Status.COMING_SOON:
            messages.info(request, f"📍 {service_check['zone'].name} : Service bientôt disponible dans votre zone ! Le paiement est autorisé.")
        elif service_check['zone'].status == ServiceZone.Status.PENDING:
            messages.info(request, f"📍 {service_check['zone'].name} : Zone en cours d'évaluation. Le paiement est autorisé.")
    elif not service_check['zone']:
        messages.info(request, "📍 Localisation non détectée. Le paiement est autorisé partout au Burkina Faso.")

    return render(request, 'payments/initiate.html', context)
>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36

                checkout_session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=line_items,
                    mode='payment',
                    success_url=(
                        settings.SITE_URL
                        + f'/paiements/{order.pk}/success/?session_id={{CHECKOUT_SESSION_ID}}'
                    ),
                    cancel_url=(
                        settings.SITE_URL
                        + f'/paiements/{order.pk}/?cancelled=1'
                    ),
                    metadata={
                        'order_id':        str(order.pk),
                        'order_reference': str(order.reference),
                    },
                    customer_email=request.user.email or None,
                )

                # On stocke juste le statut — pas de payment_method/reference sur Order
                order.status = 'processing'
                order.save(update_fields=['status'])

                return redirect(checkout_session.url, code=303)

            except stripe.error.StripeError as e:
                messages.error(request, f'Erreur Stripe : {e.user_message}')
            except Exception as e:
                messages.error(request, f'Erreur inattendue : {str(e)}')

    cancelled = request.GET.get('cancelled')
    if cancelled:
        messages.warning(request, 'Paiement annulé. Réessayez quand vous voulez.')

    return render(request, 'payments/payment.html', {
        'order':             order,
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY,
    })


@login_required
def payment_success(request, order_id):
    order      = get_object_or_404(Order, id=order_id, user=request.user)
    session_id = request.GET.get('session_id')

    if session_id and order.status != 'delivered':
        try:
            session = stripe.checkout.Session.retrieve(session_id)
            if session.payment_status == 'paid':
                order.status = 'confirmed'
                order.save(update_fields=['status'])
        except stripe.error.StripeError:
            pass

    return render(request, 'payments/success.html', {'order': order})


@login_required
def payment_failed(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'payments/failed.html', {'order': order})


@csrf_exempt
def stripe_webhook(request):
    payload        = request.body
    sig_header     = request.META.get('HTTP_STRIPE_SIGNATURE', '')
    webhook_secret = getattr(settings, 'STRIPE_WEBHOOK_SECRET', '')

    try:
        if webhook_secret:
            event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
        else:
            import json
            event = stripe.Event.construct_from(json.loads(payload), stripe.api_key)
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)

    if event['type'] == 'checkout.session.completed':
        session  = event['data']['object']
        order_id = session.get('metadata', {}).get('order_id')
        if order_id:
            try:
                order = Order.objects.get(pk=order_id)
                if session.get('payment_status') == 'paid':
                    order.status = 'confirmed'
                    order.save(update_fields=['status'])
            except Order.DoesNotExist:
                pass

    return HttpResponse(status=200)