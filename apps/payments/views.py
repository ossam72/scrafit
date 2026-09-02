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


def create_escrow_hold(buyer, seller, amount, external_reference):
    """
    Bloque le montant sur le portefeuille de l'acheteur (l'argent ne va PAS
    au vendeur tout de suite) et génère un code de confirmation à 6 chiffres.
    Le vendeur ne touchera les fonds que lorsque l'acheteur confirmera la
    livraison avec ce code — c'est le principe « zéro risque ».
    Retourne (escrow, plain_code) — plain_code n'est JAMAIS stocké en clair.
    """
    import random
    from django.contrib.auth.hashers import make_password
    from .wallet_models import WalletTransaction, Escrow

    buyer_wallet = get_or_create_wallet(buyer)
    if buyer_wallet.balance < amount:
        raise ValueError("Solde insuffisant")

    buyer_wallet.balance -= amount
    buyer_wallet.save(update_fields=['balance'])

    lock_tx = WalletTransaction.objects.create(
        sender=buyer,
        receiver=None,
        amount=amount,
        status=WalletTransaction.Status.ESCROW,
        kind=WalletTransaction.Kind.ESCROW_HOLD,
        reference=external_reference,
    )

    plain_code = f"{random.randint(0, 999999):06d}"

    escrow = Escrow.objects.create(
        buyer=buyer,
        seller=seller,
        amount=amount,
        lock_transaction=lock_tx,
        release_code_hash=make_password(plain_code),
    )
    return escrow, plain_code


def create_escrow_hold_external(buyer, seller, amount, external_reference):
    """
    Même protection que create_escrow_hold, mais pour un paiement reçu de
    l'EXTÉRIEUR (Orange Money / Moov / Wave via CinetPay) : l'argent n'a jamais
    transité par le portefeuille Polyraaga de l'acheteur, donc on ne débite rien —
    on crée directement le séquestre pour que le vendeur ne soit payé qu'après
    confirmation de réception, exactement comme pour un paiement par portefeuille.
    """
    import random
    from django.contrib.auth.hashers import make_password
    from .wallet_models import WalletTransaction, Escrow

    lock_tx = WalletTransaction.objects.create(
        sender=buyer,
        receiver=None,
        amount=amount,
        status=WalletTransaction.Status.ESCROW,
        kind=WalletTransaction.Kind.ESCROW_HOLD,
        reference=external_reference,
        notes={'source': 'cinetpay_external'},
    )

    plain_code = f"{random.randint(0, 999999):06d}"

    escrow = Escrow.objects.create(
        buyer=buyer,
        seller=seller,
        amount=amount,
        lock_transaction=lock_tx,
        release_code_hash=make_password(plain_code),
    )
    return escrow, plain_code


def release_escrow(escrow):
    """Livraison confirmée → l'argent part vers le vendeur."""
    from .wallet_models import Wallet, WalletTransaction, Escrow
    if escrow.status != Escrow.Status.PENDING:
        return False
    seller_wallet = get_or_create_wallet(escrow.seller)
    seller_wallet.balance += escrow.amount
    seller_wallet.save(update_fields=['balance'])

    WalletTransaction.objects.create(
        sender=None,
        receiver=escrow.seller,
        amount=escrow.amount,
        status=WalletTransaction.Status.COMPLETED,
        kind=WalletTransaction.Kind.ESCROW_RELEASE,
        reference=escrow.lock_transaction.reference,
    )
    escrow.status = Escrow.Status.RELEASED
    escrow.is_delivered = True
    escrow.save(update_fields=['status', 'is_delivered', 'updated_at'])
    return True


def refund_escrow(escrow):
    """Litige / annulation → l'argent revient à l'acheteur."""
    from .wallet_models import Wallet, WalletTransaction, Escrow
    if escrow.status != Escrow.Status.PENDING:
        return False
    buyer_wallet = get_or_create_wallet(escrow.buyer)
    buyer_wallet.balance += escrow.amount
    buyer_wallet.save(update_fields=['balance'])

    WalletTransaction.objects.create(
        sender=None,
        receiver=escrow.buyer,
        amount=escrow.amount,
        status=WalletTransaction.Status.COMPLETED,
        kind=WalletTransaction.Kind.ESCROW_REFUND,
        reference=escrow.lock_transaction.reference,
    )
    escrow.status = Escrow.Status.REFUNDED
    escrow.save(update_fields=['status', 'updated_at'])
    return True


def pay_out_reseller_margin(order):
    """
    Crédite la marge au revendeur quand SA commande de revente est livrée.
    Appelée depuis l'admin (ou tout futur écran agent) au moment où la
    commande passe à « livrée ». Idempotent — ne paie jamais deux fois.
    """
    if not order.is_reseller_order or order.margin_paid or not order.reseller:
        return False
    if order.margin_amount <= 0:
        order.margin_paid = True
        order.save(update_fields=['margin_paid'])
        return False

    from .wallet_models import WalletTransaction

    wallet = get_or_create_wallet(order.reseller)
    wallet.balance += order.margin_amount
    wallet.save(update_fields=['balance'])

    WalletTransaction.objects.create(
        sender=None,
        receiver=order.reseller,
        amount=order.margin_amount,
        status=WalletTransaction.Status.COMPLETED,
        kind=WalletTransaction.Kind.RESELLER_MARGIN,
        reference=f'ORDER-{order.id}-MARGIN',
    )
    order.margin_paid = True
    order.save(update_fields=['margin_paid'])

    from apps.users.alerts import create_alert
    from apps.users.models import Alert
    create_alert(
        user=order.reseller, alert_type=Alert.AlertType.MARGIN_PAID,
        title=f'Marge versée — {order.margin_amount:.0f} FCFA',
        body=f'Commande {order.reference}', link_url='/mes-reventes/',
    )
    return True
# ─────────────────────────────────────────────────────────
# Page de paiement principale
# ─────────────────────────────────────────────────────────

@login_required
def payment_page(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status in ('delivered', 'cancelled'):
        messages.info(request, 'Cette commande ne peut plus être payée.')
        return redirect('orders:detail', pk=order_id)

    # ─── Verrou d'idempotence ───────────────────────────────────────
    # Coupure réseau, double-clic, retour arrière puis renvoi du formulaire :
    # sans ce garde-fou, un paiement déjà réussi (portefeuille ou externe)
    # serait retraité — double débit, deuxième escrow, deuxième code de
    # confirmation différent du premier. Dès que la commande est confirmée,
    # on ne retraite plus rien : on renvoie directement vers la page de succès.
    if order.status in ('confirmed', 'processing'):
        messages.info(request, 'Cette commande a déjà été payée.')
        return redirect('payments:success', order_id=order.pk)

    payment_methods = Payment.Method.choices
    service_check = check_service_availability(request)
    wallet = get_or_create_wallet(request.user)

    context = {
        'order': order,
        'payment_methods': payment_methods,
        'service_zone': service_check['zone'],
        'service_available': service_check['available'],
        'payment_allowed': service_check['payment_allowed'],
        'zone_message': service_check['message'],
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY,
        'wallet_balance': wallet.balance,
        'gateways_live': settings.PAYMENT_GATEWAYS_LIVE,
        'gateway_options': [
            ('orange_money', 'Orange Money', '🟠', 'bg-orange-100'),
            ('moov_money', 'Moov Money', '🔵', 'bg-blue-100'),
            ('wave', 'Wave', '🌊', 'bg-cyan-100'),
        ],
    }

    if request.method == 'POST':
        # ── Soutien étudiant (volontaire) — s'ajoute au total avant tout traitement ──
        support_raw = request.POST.get('support_amount', '').strip().replace(' ', '')
        if support_raw:
            try:
                support_amount = Decimal(support_raw)
            except Exception:
                support_amount = Decimal('0')
            if support_amount > 0 and support_amount < 100:
                messages.error(request, "Le soutien minimum est de 100 FCFA.")
                return render(request, 'payments/payment.html', context)
        else:
            support_amount = Decimal('0')

        if support_amount != order.support_amount:
            order.support_amount = support_amount
            order.total = order.subtotal + order.delivery_fee + support_amount
            order.save(update_fields=['support_amount', 'total'])

        method = request.POST.get('method', 'cash')

        if method in ('orange_money', 'moov_money', 'wave', 'stripe') and not settings.PAYMENT_GATEWAYS_LIVE:
            messages.error(request, "Ce moyen de paiement arrive bientôt. Choisis le paiement à la livraison ou le portefeuille Polyraaga pour l'instant.")
            return render(request, 'payments/payment.html', context)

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
                    seller = None
                    if first_item:
                        product = Product.objects.filter(id=first_item.product_id).first()
                        if product:
                            seller = product.seller

                    if not seller:
                        messages.error(request, "Impossible d'identifier le vendeur de cette commande.")
                    else:
                        # Seul subtotal + livraison va au vendeur, en séquestre.
                        # Le soutien étudiant n'est jamais dû au vendeur — il est
                        # débité séparément et reste sur la plateforme.
                        seller_amount = order.subtotal + order.delivery_fee
                        escrow, plain_code = create_escrow_hold(
                            buyer=request.user,
                            seller=seller,
                            amount=Decimal(str(seller_amount)),
                            external_reference=f'ORDER-{order.id}',
                        )
                        if order.support_amount > 0:
                            wallet.balance -= order.support_amount
                            wallet.save(update_fields=['balance'])
                            from .wallet_models import WalletTransaction
                            WalletTransaction.objects.create(
                                sender=request.user,
                                receiver=None,
                                amount=order.support_amount,
                                status=WalletTransaction.Status.COMPLETED,
                                kind=WalletTransaction.Kind.SUPPORT,
                                reference=f'ORDER-{order.id}-SUPPORT',
                            )
                        # Code affiché une seule fois sur la page de succès — jamais stocké en clair
                        request.session[f'escrow_code_{order.id}'] = plain_code
                        order.status = 'confirmed'
                        order.save(update_fields=['status'])
                        messages.success(request, 'Paiement ScrafitPay réussi ! Ton argent est protégé jusqu\'à la livraison.')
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

    return render(request, 'payments/payment.html', context)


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

    # Code de confirmation de livraison — affiché une seule fois puis retiré de la session
    escrow_code = request.session.pop(f'escrow_code_{order.id}', None)

    # Pour les paiements CinetPay (Orange Money / Moov / Wave), le code est déposé
    # par le webhook côté serveur (pas de session disponible à ce moment-là) —
    # on le récupère ici et on l'efface immédiatement, même principe d'affichage unique.
    if not escrow_code:
        payment = Payment.objects.filter(
            order=order, status='completed'
        ).exclude(method='scrafit_wallet').order_by('-completed_at').first()
        if payment and payment.provider_data.get('pending_release_code'):
            escrow_code = payment.provider_data.pop('pending_release_code')
            payment.save(update_fields=['provider_data'])

    return render(request, 'payments/success.html', {'order': order, 'escrow_code': escrow_code})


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

    # ─── Verrou d'idempotence ───────────────────────────────────────
    # Un fournisseur de paiement peut renvoyer le même webhook plusieurs fois
    # (coupure réseau, absence d'accusé de réception à temps, etc.). Sans ce
    # garde-fou, chaque rejeu créerait un NOUVEL escrow avec un NOUVEAU code —
    # c'est ce qui provoquait les codes multiples pour un même paiement.
    if payment.status == 'completed':
        return HttpResponse(status=200)

    status = request.POST.get('cpm_result') or request.POST.get('status')
    if status in ('00', 'ACCEPTED'):
        payment.status = 'completed'
        payment.completed_at = timezone.now()
        payment.save()
        payment.order.status = 'confirmed'
        payment.order.save(update_fields=['status'])

        # Même protection « zéro risque » que pour les paiements par portefeuille :
        # l'argent est séquestré jusqu'à confirmation de réception par l'acheteur.
        from apps.catalogue.models import Product
        first_item = payment.order.items.first()
        seller = None
        if first_item:
            product = Product.objects.filter(id=first_item.product_id).first()
            if product:
                seller = product.seller

        if seller:
            try:
                seller_amount = payment.order.subtotal + payment.order.delivery_fee
                escrow, plain_code = create_escrow_hold_external(
                    buyer=payment.user,
                    seller=seller,
                    amount=seller_amount,
                    external_reference=f'ORDER-{payment.order.id}',
                )
                if payment.order.support_amount > 0:
                    from .wallet_models import WalletTransaction
                    WalletTransaction.objects.create(
                        sender=payment.user,
                        receiver=None,
                        amount=payment.order.support_amount,
                        status=WalletTransaction.Status.COMPLETED,
                        kind=WalletTransaction.Kind.SUPPORT,
                        reference=f'ORDER-{payment.order.id}-SUPPORT',
                        notes={'source': 'cinetpay_external'},
                    )
                # Webhook = pas de session navigateur ici. Code stocké temporairement
                # pour être affiché UNE fois sur la page de succès, puis effacé.
                payment.provider_data['pending_release_code'] = plain_code
                payment.save(update_fields=['provider_data'])
            except Exception:
                pass
    else:
        payment.status = 'failed'
        payment.save()

    return HttpResponse(status=200)

# ─────────────────────────────────────────────────────────
# Confirmation de livraison — libère l'argent au vendeur
# ─────────────────────────────────────────────────────────

@login_required
def confirm_delivery(request, order_id):
    """
    L'acheteur ressaisit le code à 6 chiffres qui lui a été montré au moment
    du paiement, une fois la commande reçue et vérifiée. Si le code
    correspond, l'argent séquestré part enfin vers le vendeur. Tant que ce
    code n'est pas saisi, le vendeur n'est pas payé — c'est ce qui protège
    l'acheteur contre l'arnaque.
    """
    from django.contrib.auth.hashers import check_password
    from .wallet_models import Escrow

    order = get_object_or_404(Order, id=order_id, user=request.user)
    escrow = Escrow.objects.filter(
        lock_transaction__reference=f'ORDER-{order.id}',
        status=Escrow.Status.PENDING,
    ).first()

    if request.method == 'POST':
        code = request.POST.get('code', '').strip()
        if not escrow:
            messages.error(request, "Aucun paiement séquestré trouvé pour cette commande.")
        elif check_password(code, escrow.release_code_hash):
            release_escrow(escrow)
            order.status = 'delivered'
            order.save(update_fields=['status'])
            messages.success(request, "Livraison confirmée — le vendeur a été payé. Merci !")
            return redirect('orders:detail', pk=order.id)
        else:
            messages.error(request, "Code incorrect. Vérifie le code donné par le livreur.")

    return render(request, 'payments/confirm_delivery.html', {'order': order, 'escrow': escrow})


@login_required
def report_delivery_issue(request, order_id):
    """
    L'acheteur signale un problème (produit non reçu, non conforme...).
    L'argent reste bloqué — ni versé au vendeur, ni rendu automatiquement —
    en attente d'un arbitrage. C'est la protection symétrique de
    confirm_delivery : aucune des deux parties ne peut abuser de l'autre.
    """
    from .wallet_models import Escrow

    order = get_object_or_404(Order, id=order_id, user=request.user)
    escrow = Escrow.objects.filter(
        lock_transaction__reference=f'ORDER-{order.id}',
        status=Escrow.Status.PENDING,
    ).first()

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        if escrow and reason:
            order.status = 'processing'
            order.save(update_fields=['status'])
            messages.success(
                request,
                "Litige enregistré. Ton argent reste protégé et ne sera versé au vendeur "
                "qu'après vérification par notre équipe."
            )
            return redirect('orders:detail', pk=order.id)
        messages.error(request, "Merci de préciser le problème rencontré.")

    return render(request, 'payments/report_issue.html', {'order': order})


# ─────────────────────────────────────────────────────────
# Rechargement du portefeuille ScrafitPay
# ─────────────────────────────────────────────────────────

@login_required
def wallet_deposit(request):
    """
    Sans dépôt, le portefeuille ScrafitPay reste à 0 pour tout le monde —
    cette vue permet de le recharger via Mobile Money (CinetPay), comme
    un dépôt Wave/Orange Money classique.
    """
    wallet = get_or_create_wallet(request.user)

    if request.method == 'POST':
        try:
            amount = Decimal(request.POST.get('amount', '0'))
        except Exception:
            amount = Decimal('0')

        if amount < 500:
            messages.error(request, "Le montant minimum de rechargement est 500 FCFA.")
        else:
            deposit_ref = f'DEPOSIT-{request.user.id}-{int(timezone.now().timestamp())}'
            url = "https://api-checkout.cinetpay.com/v2/payment"
            data = {
                "apikey": settings.CINETPAY_API_KEY,
                "site_id": settings.CINETPAY_SITE_ID,
                "transaction_id": deposit_ref,
                "amount": int(amount),
                "currency": "XOF",
                "description": "Rechargement portefeuille ScrafitPay",
                "return_url": settings.SITE_URL + "/paiements/portefeuille/",
                "notify_url": settings.SITE_URL + "/paiements/webhook/cinetpay-depot/",
                "customer_name": request.user.first_name or request.user.username,
                "customer_email": request.user.email or "client@scrafit.bf",
            }
            try:
                resp = requests.post(url, json=data, timeout=15).json()
                if resp.get('code') == '201':
                    from .wallet_models import WalletTransaction
                    WalletTransaction.objects.create(
                        sender=None,
                        receiver=request.user,
                        amount=amount,
                        status=WalletTransaction.Status.PENDING,
                        kind=WalletTransaction.Kind.DEPOSIT,
                        reference=deposit_ref,
                    )
                    return redirect(resp['data']['payment_url'])
                else:
                    messages.error(request, resp.get('message', 'Échec du rechargement.'))
            except requests.RequestException as e:
                messages.error(request, f"Erreur réseau : {str(e)}")

    return render(request, 'payments/wallet.html', {'wallet': wallet})


@csrf_exempt
def cinetpay_deposit_webhook(request):
    """Confirme un dépôt CinetPay et crédite le portefeuille."""
    from .wallet_models import WalletTransaction

    transaction_id = request.POST.get('cpm_trans_id') or request.POST.get('transaction_id')
    status = request.POST.get('cpm_result') or request.POST.get('status')
    if not transaction_id:
        return HttpResponse(status=400)

    try:
        tx = WalletTransaction.objects.get(reference=transaction_id, kind=WalletTransaction.Kind.DEPOSIT)
    except WalletTransaction.DoesNotExist:
        return HttpResponse(status=404)

    if tx.status == WalletTransaction.Status.COMPLETED:
        return HttpResponse(status=200)

    if status in ('00', 'ACCEPTED'):
        wallet = get_or_create_wallet(tx.receiver)
        wallet.balance += tx.amount
        wallet.save(update_fields=['balance'])
        tx.status = WalletTransaction.Status.COMPLETED
        tx.save(update_fields=['status'])
    else:
        tx.status = WalletTransaction.Status.FAILED
        tx.save(update_fields=['status'])

    return HttpResponse(status=200)