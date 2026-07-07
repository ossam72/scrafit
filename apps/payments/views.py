import stripe
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
from apps.orders.models import Order

stripe.api_key = settings.STRIPE_SECRET_KEY


@login_required
def payment_page(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status in ('delivered', 'cancelled'):
        messages.info(request, 'Cette commande ne peut plus être payée.')
        return redirect('orders:detail', pk=order_id)

    if request.method == 'POST':
        method = request.POST.get('method', 'stripe')

        # ── Cash à la livraison ─────────────────────────────────────
        if method == 'cash':
            order.status = 'confirmed'
            order.save(update_fields=['status'])
            messages.success(request, 'Commande confirmée ! Vous paierez à la réception.')
            return redirect('payments:success', order_id=order.pk)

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