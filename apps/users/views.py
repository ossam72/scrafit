from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from apps.prices.models import PriceAlert

User = get_user_model()


def login_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    error = None

    if request.method == 'POST':
        email    = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        # Authentification par email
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

        # Validations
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

                # Champs optionnels si ton modèle User les a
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
    return render(request, 'users/profile.html', {
        'user': request.user,
<<<<<<< HEAD
    })
=======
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

        # Mise à jour de la géolocalisation
        lat = request.POST.get('latitude')
        lng = request.POST.get('longitude')
        if lat and lng:
            try:
                user.latitude = float(lat)
                user.longitude = float(lng)
                user.location_updated = timezone.now()
            except ValueError:
                pass  # Ignore les valeurs invalides

        if request.FILES.get('avatar'):
            user.avatar = request.FILES['avatar']
        user.save()
        messages.success(request, 'Profil mis à jour avec succès ✓')
        return redirect('users:profile')
    return render(request, 'users/profile_edit.html', {'user': request.user})

@login_required
def addresses(request):
    if request.method == 'POST':
        from apps.users.models import Address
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
>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36


@login_required
def my_price_alerts(request):
    alerts = PriceAlert.objects.filter(user=request.user).select_related('product', 'market')
    return render(request, 'users/my_price_alerts.html', {'alerts': alerts})


@login_required
def delete_price_alert(request, alert_id):
    from apps.prices.models import PriceAlert
    from django.shortcuts import get_object_or_404
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    alert.delete()
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    alert.delete()
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    alert.delete()
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    alert.delete()
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')
    messages.success(request, "Alerte supprimée.")
    return redirect('users:my_price_alerts')