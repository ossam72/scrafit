"""
Scrafit — Vues Paiements
Intégration CinetPay (Orange Money, Moov, Wave, Carte)
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import requests, json
from .models import Payment
from apps.orders.models import Order


@login_required
def initiate(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    payments_methods = Payment.Method.choices
    context = {'order': order, 'payment_methods': payments_methods}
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

        # CinetPay — Orange Money, Moov, Wave, Carte
        cinetpay_response = _initiate_cinetpay(payment, request)
        if cinetpay_response.get('code') == '201':
            return redirect(cinetpay_response['data']['payment_url'])
        else:
            payment.status = 'failed'
            payment.failure_reason = cinetpay_response.get('message', 'Erreur inconnue')
            payment.save()
            messages.error(request, f"Échec du paiement : {payment.failure_reason}")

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
