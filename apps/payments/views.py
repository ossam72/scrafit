"""
Scrafit — Vues Paiements
Intégration Stripe (carte) + CinetPay (Orange Money, Moov, Wave) + ScrafitPay wallet
"""
import json
from decimal import Decimal

import stripe
import requests
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
from django.utils import timezone

from apps.orders.models import Order
from apps.catalogue.models import ServiceZone
from .models import Payment

stripe.api_key = settings.STRIPE_SECRET_KEY


# ─────────────────────────────────────────────────────────
# Zones de service
# ─────────────────────────────────────────────────────────

def get_service_zone_for_location(lat, lng):
    """Trouve la zone de service pour une position géographique."""
    zones = ServiceZone.objects.filter(is_active=True)
    for zone in zones:
        if zone.is_point_in_zone(lat, lng):
            return zone
    return None


def check_service_availability(request):
    """Vérifie la disponibilité du service pour la localisation de l'utilisateur."""
    user_lat = request.session.get('user_latitude')
    user_lng = request.session.get('user_longitude')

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

    return {
        'zone': None,
        'available': False,
        'payment_allowed': True,
        'message': 'Service bientôt disponible dans votre zone'
    }


# ─────────────────────────────────────────────────────────
# CinetPay
# ─────────────────────────────────────────────────────────

def _initiate_cinetpay(payment, request):
    """Initie une transaction CinetPay et renvoie la réponse API."""
    url = "https://api-checkout.cinetpay.com/v2/payment"
    data = {
        "apikey": settings.CINETPAY_API_KEY,
        "site_id": settings.CINETPAY_SITE_ID,
        "transaction_id": str(payment.id),
        "amount": int(payment.amount),
        "currency": "XOF",
        "description": f"Commande {payment.order.reference}",
        "return_url": settings.SITE_URL + f"/paiements/{payment.order.id}/success/",
        "notify_url": settings.SITE_URL + "/paiements/webhook/cinetpay/",
        "customer_name": request.user.first_name or request.user.username,
        "customer_email": request.user.email or "client@scrafit.bf",
    }
    try:
        resp = requests.post(url, json=data, timeout=15)
        return resp.json()
    except requests.RequestException as e:
        return {'code': 'ERROR', 'message': str(e)}


# ─────────────────────────────────────────────────────────
# ScrafitPay Wallet
# ─────────────────────────────────────────────────────────

def get_or_create_wallet(user):
    from .wallet_models import Wallet
    wallet, _ = Wallet.objects.get_or_create(user=user)
    return wallet


def create_escrow_hold(buyer, seller_id, amount, external_reference):
    from .wallet_models import Wallet, WalletTransaction, Escrow
    buyer_wallet = get_or_create_wallet(buyer)
    buyer_wallet.balance -= amount
    buyer_wallet.save(update_fields=['balance'])

    escrow = Escrow.objects.create(
        buyer=buyer,
        seller_id=seller_id,
        amount=amount,
        status='held',
        external_reference=external_reference,
    )
    WalletTransaction.objects.create(
        wallet=buyer_wallet,
        amount=-amount,
        type='escrow_hold',
        reference=external_reference,
    )
    return escrow


# ─────────────────────────────────────────────────────────
# Page de paiement principale
# ─────────────────────────────────────────────────────────

@login_required
def payment_page(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status in ('delivered', 'cancelled'):
        messages.info(request, 'Cette commande ne peut plus être payée.')
        return redirect('orders:detail', pk=order_id)

    payment_methods = Payment.Method.choices
    service_check = check_service_availability(request)

    context = {
        'order': order,
        'payment_methods': payment_methods,
        'service_zone': service_check['zone'],
        'service_available': service_check['available'],
        'payment_allowed': service_check['payment_allowed'],
        'zone_message': service_check['message'],
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY,
    }

    if request.method == 'POST':
        method = request.POST.get('method', 'stripe')

        # ── Cash à la livraison ─────────────────────────────────────
        if method == 'cash':
            order.status = 'confirmed'
            order.save(update_fields=['status'])
            messages.success(request, 'Commande confirmée ! Vous paierez à la réception.')
            return redirect('payments:success', order_id=order.pk)

        # ── Stripe Checkout (carte) ──────────────────────────────────
        if method == 'stripe':
            try:
                line_items = []
                for item in order.items.all():
                    line_items.append({
                        'price_data': {
                            'currency': 'xof',
                            'unit_amount': int(item.unit_price),
                            'product_data': {'name': item.product_name},
                        },
                        'quantity': item.quantity,
                    })

                if order.delivery_fee:
                    line_items.append({
                        'price_data': {
                            'currency': 'xof',
                            'unit_amount': int(order.delivery_fee),
                            'product_data': {'name': 'Frais de livraison'},
                        },
                        'quantity': 1,
                    })

                checkout_session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=line_items,
                    mode='payment',
                    success_url=(
                        settings.SITE_URL
                        + f'/paiements/{order.pk}/success/?session_id={{CHECKOUT_SESSION_ID}}'
                    ),
                    cancel_url=(
                        settings.SITE_URL + f'/paiements/{order.pk}/?cancelled=1'
                    ),
                    metadata={
                        'order_id': str(order.pk),
                        'order_reference': str(order.reference),
                    },
                    customer_email=request.user.email or None,
                )

                order.status = 'processing'
                order.save(update_fields=['status'])

                return redirect(checkout_session.url, code=303)

            except stripe.error.StripeError as e:
                messages.error(request, f'Erreur Stripe : {e.user_message}')
            except Exception as e:
                messages.error(request, f'Erreur inattendue : {str(e)}')

        # ── ScrafitPay wallet ─────────────────────────────────────────
        elif method == 'scrafit_wallet':
            try:
                wallet = get_or_create_wallet(request.user)
                if wallet.balance >= order.total:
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
                    messages.success(request, 'Paiement ScrafitPay réussi !')
                    return redirect('payments:success', order_id=order.id)
                else:
                    messages.error(request, 'Solde insuffisant dans le portefeuille ScrafitPay.')
            except Exception as e:
                messages.error(request, f"Erreur ScrafitPay : {str(e)}")

        # ── CinetPay — Orange Money, Moov, Wave ────────────────────────
        else:
            payment = Payment.objects.create(
                order=order,
                user=request.user,
                amount=order.total,
                method=method,
                status='pending',
            )
            cinetpay_response = _initiate_cinetpay(payment, request)
            if cinetpay_response.get('code') == '201':
                return redirect(cinetpay_response['data']['payment_url'])
            else:
                payment.status = 'failed'
                payment.failure_reason = cinetpay_response.get('message', 'Erreur inconnue')
                payment.save()
                messages.error(request, f"Échec du paiement : {payment.failure_reason}")

    # Messages informatifs sur la zone de service
    if not service_check['available'] and service_check['zone']:
        if service_check['zone'].status == ServiceZone.Status.COMING_SOON:
            messages.info(request, f"📍 {service_check['zone'].name} : Service bientôt disponible dans votre zone ! Le paiement est autorisé.")
        elif service_check['zone'].status == ServiceZone.Status.PENDING:
            messages.info(request, f"📍 {service_check['zone'].name} : Zone en cours d'évaluation. Le paiement est autorisé.")
    elif not service_check['zone']:
        messages.info(request, "📍 Localisation non détectée. Le paiement est autorisé partout au Burkina Faso.")

    cancelled = request.GET.get('cancelled')
    if cancelled:
        messages.warning(request, 'Paiement annulé. Réessayez quand vous voulez.')

    return render(request, 'payments/initiate.html', context)


@login_required
def payment_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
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
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE', '')
    webhook_secret = getattr(settings, 'STRIPE_WEBHOOK_SECRET', '')

    try:
        if webhook_secret:
            event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
        else:
            event = stripe.Event.construct_from(json.loads(payload), stripe.api_key)
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)

    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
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


@csrf_exempt
def cinetpay_webhook(request):
    """Callback CinetPay après paiement Orange Money / Moov / Wave."""
    transaction_id = request.POST.get('cpm_trans_id') or request.POST.get('transaction_id')
    if not transaction_id:
        return HttpResponse(status=400)

    try:
        payment = Payment.objects.get(id=transaction_id)
    except Payment.DoesNotExist:
        return HttpResponse(status=404)

    status = request.POST.get('cpm_result') or request.POST.get('status')
    if status in ('00', 'ACCEPTED'):
        payment.status = 'completed'
        payment.completed_at = timezone.now()
        payment.save()
        payment.order.status = 'confirmed'
        payment.order.save(update_fields=['status'])
    else:
        payment.status = 'failed'
        payment.save()

    return HttpResponse(status=200)