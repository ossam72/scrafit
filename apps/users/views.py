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
    })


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