from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from apps.prices.models import PriceAlert
from apps.orders.models import Order
from apps.catalogue.models import Product
from apps.users.models import Address

User = get_user_model()


def login_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    error = None

    if request.method == 'POST':
        email    = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=email, password=password)

        if user is None:
            try:
                u = User.objects.get(email=email)
                user = authenticate(request, username=u.username, password=password)
            except User.DoesNotExist:
                pass

        if user is not None and user.is_active:
            login(request, user)
            next_url = request.GET.get('next', '/')
            return redirect(next_url)
        else:
            error = 'Email ou mot de passe incorrect.'

    return render(request, 'users/login.html', {'error': error})


def logout_view(request):
    logout(request)
    return redirect('/')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        email      = request.POST.get('email', '').strip()
        password1  = request.POST.get('password1', '')
        password2  = request.POST.get('password2', '')
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        phone      = request.POST.get('phone', '').strip()
        city       = request.POST.get('city', '').strip()
        role       = request.POST.get('account_type', 'buyer')

        if not email or not password1:
            messages.error(request, 'Email et mot de passe requis.')
        elif password1 != password2:
            messages.error(request, 'Les mots de passe ne correspondent pas.')
        elif len(password1) < 6:
            messages.error(request, 'Le mot de passe doit contenir au moins 6 caractères.')
        elif User.objects.filter(email=email).exists():
            messages.error(request, 'Cet email est déjà utilisé.')
        else:
            try:
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    password=password1,
                    first_name=first_name,
                    last_name=last_name,
                )

                if hasattr(user, 'phone'):
                    user.phone = phone
                if hasattr(user, 'city'):
                    user.city = city
                if hasattr(user, 'role'):
                    user.role = role
                user.save()

                login(request, user)
                messages.success(request, f'Bienvenue {first_name} ! Votre compte a été créé.')
                return redirect('/')

            except Exception as e:
                messages.error(request, f'Erreur lors de la création du compte : {e}')

    return render(request, 'users/register.html')


@login_required
def profile_view(request):
    context = {
        'user': request.user,
        'orders_count': Order.objects.filter(user=request.user).count(),
        'recent_orders': Order.objects.filter(user=request.user).order_by('-created_at')[:5],
        'alerts_count': PriceAlert.objects.filter(user=request.user, is_active=True).count(),
        'active_alerts': PriceAlert.objects.filter(user=request.user, is_active=True)[:5],
        'addresses_count': request.user.addresses.count(),
        'products_count': Product.objects.filter(seller=request.user).count() if request.user.is_seller else 0,
    }
    return render(request, 'users/profile.html', context)


@login_required
def profile_edit(request):
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', '')
        user.last_name  = request.POST.get('last_name', '')
        user.email      = request.POST.get('email', '')
        user.phone      = request.POST.get('phone', '')
        user.city       = request.POST.get('city', '')
        user.address    = request.POST.get('address', '')
        user.orange_money_number = request.POST.get('orange_money_number', '')
        user.moov_money_number   = request.POST.get('moov_money_number', '')
        user.wave_number         = request.POST.get('wave_number', '')

        lat = request.POST.get('latitude')
        lng = request.POST.get('longitude')
        if lat and lng:
            try:
                user.latitude = float(lat)
                user.longitude = float(lng)
                user.location_updated = timezone.now()
            except ValueError:
                pass

        if request.FILES.get('avatar'):
            user.avatar = request.FILES['avatar']
        user.save()
        messages.success(request, 'Profil mis à jour avec succès ✓')
        return redirect('users:profile')
    return render(request, 'users/profile_edit.html', {'user': request.user})


@login_required
def addresses(request):
    if request.method == 'POST':
        Address.objects.create(
            user=request.user,
            label=request.POST.get('label', 'Maison'),
            recipient=request.POST.get('recipient'),
            phone=request.POST.get('phone'),
            street=request.POST.get('street'),
            city=request.POST.get('city', 'Ouagadougou'),
            is_default=request.POST.get('is_default') == '1',
        )
        messages.success(request, 'Adresse ajoutée !')
        return redirect('users:addresses')
    addresses = request.user.addresses.all()
    return render(request, 'users/addresses.html', {'addresses': addresses})


@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'users/my_orders.html', {'orders': orders})


@login_required
def my_price_alerts(request):
    alerts = PriceAlert.objects.filter(user=request.user).select_related('product', 'market')
    return render(request, 'users/my_price_alerts.html', {'alerts': alerts})


@login_required
def delete_price_alert(request, alert_id):
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    alert.delete()
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')

# ── PolyRaaga Dot — équivalent Flipkart Plus (fidélité) ──────────
@login_required
def polyraaga_dot(request):
    """Statut de fidélité calculé sur les vraies commandes livrées de l'utilisateur."""
    from django.db.models import Sum, Count
    stats = Order.objects.filter(user=request.user, status='delivered').aggregate(
        total_spent=Sum('total'), order_count=Count('id')
    )
    total_spent = stats['total_spent'] or 0
    order_count = stats['order_count'] or 0

    # Paliers de fidélité (seuils basés sur le montant total dépensé, en FCFA)
    if total_spent >= 500_000:
        tier, tier_next, tier_progress = 'Or', None, 100
    elif total_spent >= 150_000:
        tier, tier_next, tier_progress = 'Argent', 500_000, int(total_spent / 500_000 * 100)
    else:
        tier, tier_next, tier_progress = 'Bronze', 150_000, int(total_spent / 150_000 * 100)

    context = {
        'total_spent': total_spent,
        'order_count': order_count,
        'tier': tier,
        'tier_next': tier_next,
        'tier_progress': min(tier_progress, 100),
        'tier_remaining': max((tier_next or 0) - total_spent, 0) if tier_next else 0,
    }
    return render(request, 'users/polyraaga_dot.html', context)


# ── Récompenses ────────────────────────────────────────────────
@login_required
def rewards(request):
    """1 point PolyRaaga pour 1 000 FCFA dépensés sur commandes livrées — calcul réel, pas simulé."""
    from django.db.models import Sum
    total_spent = Order.objects.filter(
        user=request.user, status='delivered'
    ).aggregate(s=Sum('total'))['s'] or 0
    points = int(total_spent // 1000)
    orders = Order.objects.filter(user=request.user, status='delivered').order_by('-created_at')[:20]
    return render(request, 'users/rewards.html', {'points': points, 'orders': orders})


# ── Carte cadeau ──────────────────────────────────────────────
@login_required
def gift_card(request):
    """Page carte cadeau — l'achat/envoi réel nécessite un moyen de paiement, pas encore branché."""
    return render(request, 'users/gift_card.html')


# ── Préférences de notification ──────────────────────────────
@login_required
def notification_preferences(request):
    if request.method == 'POST':
        request.user.notify_email = request.POST.get('notify_email') == '1'
        request.user.notify_sms = request.POST.get('notify_sms') == '1'
        request.user.notify_promotions = request.POST.get('notify_promotions') == '1'
        request.user.notify_order_updates = request.POST.get('notify_order_updates') == '1'
        request.user.save(update_fields=[
            'notify_email', 'notify_sms', 'notify_promotions', 'notify_order_updates'
        ])
        messages.success(request, 'Préférences de notification mises à jour.')
        return redirect('users:notification_preferences')
    return render(request, 'users/notification_preferences.html')


# ── Télécharger l'application (PWA) ────────────────────────────
def download_app(request):
    return render(request, 'users/download_app.html')

@login_required
def alerts_list(request):
    from apps.users.models import Alert
    alerts = Alert.objects.filter(recipient=request.user)[:50]
    return render(request, 'users/alerts_list.html', {'alerts': alerts})


@login_required
def alerts_mark_read(request):
    from apps.users.models import Alert
    Alert.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', '/'))


@login_required
def alerts_dropdown(request):
    from apps.users.models import Alert
    alerts = Alert.objects.filter(recipient=request.user)[:8]
    unread_count = Alert.objects.filter(recipient=request.user, is_read=False).count()
    return JsonResponse({
        'unread_count': unread_count,
        'alerts': [
            {'id': a.id, 'title': a.title, 'body': a.body, 'link_url': a.link_url,
             'is_read': a.is_read, 'created_at': a.created_at.strftime('%d/%m %H:%M')}
            for a in alerts
        ],
    })


@login_required
def alert_preferences(request):
    from apps.users.models import Alert, AlertPreference
    if request.method == 'POST':
        for value, _label in Alert.AlertType.choices:
            AlertPreference.objects.update_or_create(
                user=request.user, alert_type=value,
                defaults={
                    'in_app_enabled': request.POST.get(f'in_app_{value}') == '1',
                    'whatsapp_enabled': request.POST.get(f'whatsapp_{value}') == '1',
                }
            )
        messages.success(request, 'Préférences d\'alertes mises à jour.')
        return redirect('users:alert_preferences')

    prefs = {p.alert_type: p for p in AlertPreference.objects.filter(user=request.user)}
    rows = [
        {'type': value, 'label': label,
         'in_app': prefs[value].in_app_enabled if value in prefs else True,
         'whatsapp': prefs[value].whatsapp_enabled if value in prefs else True}
        for value, label in Alert.AlertType.choices
    ]
    return render(request, 'users/alert_preferences.html', {'rows': rows})