from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
import json
from .models import MarketSource, PriceRecord, PriceTrend, PriceAlert
from apps.catalogue.models import Product, Category


def price_dashboard(request):
    """Dashboard prix : comparaison marchés, tendances."""
    markets  = MarketSource.objects.filter(is_active=True)
    # 20 derniers relevés tous marchés confondus
    records  = PriceRecord.objects.select_related('product', 'market').order_by('-recorded_at')[:20]
    # Catégories pour filtre
    categories = Category.objects.filter(is_active=True)
    context = {'markets': markets, 'recent_records': records, 'categories': categories}
    return render(request, 'prices/dashboard.html', context)


def product_prices(request, slug):
    """Historique et comparaison des prix d'un produit spécifique."""
    product  = get_object_or_404(Product, slug=slug, status='active')
    records  = PriceRecord.objects.filter(product=product).select_related('market').order_by('-recorded_at')[:60]
    markets  = MarketSource.objects.filter(is_active=True)

    # Données JSON pour Plotly
    chart_data = {}
    for r in records:
        m = r.market.name
        if m not in chart_data:
            chart_data[m] = {'dates': [], 'prices': []}
        chart_data[m]['dates'].append(r.recorded_at.strftime('%Y-%m-%d'))
        chart_data[m]['prices'].append(float(r.price))

    context = {
        'product': product,
        'records': records,
        'markets': markets,
        'chart_data_json': json.dumps(chart_data),
        'variation_7j': PriceRecord.price_variation(product, days=7),
    }
    return render(request, 'prices/product_prices.html', context)


@login_required
def report_price(request):
    """Formulaire de saisie manuelle de prix (agents terrain et utilisateurs)."""
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        market_id  = request.POST.get('market_id')
        price      = request.POST.get('price')
        unit       = request.POST.get('unit', 'kg')

        try:
            product = Product.objects.get(id=product_id, status='active')
            market  = MarketSource.objects.get(id=market_id, is_active=True)
            role    = 'agent' if request.user.is_agent else 'user'
            PriceRecord.objects.create(
                product=product, market=market,
                price=int(price), unit=unit,
                recorded_by=role, agent=request.user if request.user.is_agent else None,
            )
            messages.success(request, f'Prix de {product.name} signalé. Merci !')
            return redirect('prices:dashboard')
        except Exception as e:
            messages.error(request, f'Erreur : {e}')

    products = Product.objects.filter(status='active')
    markets  = MarketSource.objects.filter(is_active=True)
    return render(request, 'prices/report_price.html', {'products': products, 'markets': markets})


@login_required
def create_alert(request, product_id):
    product = get_object_or_404(Product, id=product_id, status='active')
    if request.method == 'POST':
        PriceAlert.objects.create(
            user=request.user,
            product=product,
            alert_type=request.POST.get('alert_type'),
            threshold_price=request.POST.get('threshold_price') or None,
            notify_via=request.POST.get('notify_via', 'email'),
        )
        messages.success(request, f'Alerte créée pour {product.name} !')
        return redirect('prices:product_prices', slug=product.slug)
    return render(request, 'prices/create_alert.html', {'product': product})
