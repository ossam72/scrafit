from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import UserRegistrationForm, UserProfileForm
from .models import User, Address
from apps.orders.models import Order
from apps.prices.models import PriceAlert


def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Bienvenue sur Scrafit, {user.first_name or user.username} !')
            return redirect('catalogue:home')
    else:
        form = UserRegistrationForm()
    return render(request, 'users/register.html', {'form': form})


@login_required
def profile(request):
    from apps.orders.models import Order
    from apps.prices.models import PriceAlert
    from apps.catalogue.models import Product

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


@login_required
def my_price_alerts(request):
    alerts = PriceAlert.objects.filter(user=request.user).select_related('product', 'market')
    return render(request, 'users/my_price_alerts.html', {'alerts': alerts})
