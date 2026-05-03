"""
Scrafit — Vues Paiements
Intégration CinetPay (Orange Money, Moov, Wave, Carte) et ScrafitPay wallet
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
import requests, json
from decimal import Decimal
from .models import Payment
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


@login_required
def initiate(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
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

    if request.method == 'POST':
        method     = request.POST.get('method', 'cinetpay')
        phone      = request.POST.get('phone', '')

        payment = Payment.objects.create(
            order=order,
            user=request.user,
            method=method,
            amount=order.total,
            phone_number=phone,
        )

        if method == 'cash':
            order.status = 'confirmed'
            order.save(update_fields=['status'])
            payment.status = 'pending'
            payment.save(update_fields=['status'])
            messages.success(request, 'Commande confirmée ! Paiement à la livraison.')
            return redirect('payments:success', order_id=order.id)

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


def _initiate_cinetpay(payment, request):
    """Appel API CinetPay."""
    try:
        response = requests.post(
            'https://api-checkout.cinetpay.com/v2/payment',
            json={
                'apikey': settings.CINETPAY_API_KEY,
                'site_id': settings.CINETPAY_SITE_ID,
                'transaction_id': str(payment.id),
                'amount': int(payment.amount),
                'currency': 'XOF',
                'description': f'Scrafit — Commande #{payment.order.reference}',
                'return_url': request.build_absolute_uri(f'/paiements/succes/{payment.order.id}/'),
                'notify_url': request.build_absolute_uri('/paiements/callback/'),
                'customer_phone_number': payment.phone_number,
                'channels': 'ALL',
            },
            timeout=15
        )
        return response.json()
    except Exception as e:
        return {'code': '500', 'message': str(e)}


@csrf_exempt
def callback(request):
    """Webhook CinetPay — confirmation paiement."""
    if request.method == 'POST':
        try:
            data       = json.loads(request.body)
            tx_id      = data.get('cpm_trans_id')
            status     = data.get('cpm_result')
            payment    = Payment.objects.get(id=tx_id)

            if status == '00':  # Succès CinetPay
                from django.utils import timezone
                payment.status = 'completed'
                payment.provider_ref  = data.get('cpm_payid', '')
                payment.provider_data = data
                payment.completed_at  = timezone.now()
                payment.save()
                payment.order.status = 'confirmed'
                payment.order.save(update_fields=['status'])
            else:
                payment.status = 'failed'
                payment.failure_reason = data.get('cpm_error_message', '')
                payment.save()

        except Exception:
            pass
    return JsonResponse({'status': 'ok'})


@login_required
def success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'payments/success.html', {'order': order})
