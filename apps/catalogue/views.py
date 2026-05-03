"""
Scrafit — Vues Catalogue
Home, ProductList, ProductDetail, Search, Cart, Seller
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
from .models import Product, Category, Cart, CartItem, Review, EssentialCategory, Brand


def home(request):
    from apps.prices.models import PriceRecord, MarketSource

    featured      = Product.objects.filter(status='active', is_featured=True)[:8]
    categories    = Category.objects.filter(is_active=True, parent=None)[:6]
    recent        = Product.objects.filter(status='active').order_by('-created_at')[:8]

    latest_prices = PriceRecord.objects.select_related(
        'product', 'market'
    ).order_by('product_id', '-recorded_at')[:8]

    ticker_prices = PriceRecord.objects.select_related(
        'product', 'market'
    ).order_by('-recorded_at')[:20]

    essentials = EssentialCategory.objects.filter(is_active=True)[:12]
    brands     = Brand.objects.filter(is_featured=True)[:12]

    context = {
        'featured_products':   featured,
        'categories':          categories,
        'recent_products':     recent,
        'latest_prices':       latest_prices,
        'ticker_prices':       ticker_prices,
        'essentials':          essentials,
        'brands':              brands,
        'products_count':      Product.objects.filter(status='active').count(),
        'markets_count':       MarketSource.objects.filter(is_active=True).count(),
        'price_records_count': PriceRecord.objects.count(),
    }
    return render(request, 'catalogue/home.html', context)


def brand_detail(request, slug):
    brand    = get_object_or_404(Brand, slug=slug)
    products = brand.products.filter(status='active').select_related('category')

    sort = request.GET.get('tri', '-created_at')
    if sort in ['-created_at', 'price', '-price', '-views_count']:
        products = products.order_by(sort)

    paginator = Paginator(products, 20)
    page      = paginator.get_page(request.GET.get('page'))

    return render(request, 'catalogue/brand_detail.html', {
        'brand':    brand,
        'products': page,
    })


def product_list(request):
    products = Product.objects.filter(status='active').select_related('category', 'seller')

    category_slug = request.GET.get('categorie')
    min_price     = request.GET.get('prix_min')
    max_price     = request.GET.get('prix_max')
    sort          = request.GET.get('tri', '-created_at')

    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(
            Q(category=category) | Q(category__parent=category)
        )
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)

    ALLOWED_SORTS = ['-created_at', 'price', '-price', '-views_count']
    if sort in ALLOWED_SORTS:
        products = products.order_by(sort)

    paginator = Paginator(products, 20)
    page      = paginator.get_page(request.GET.get('page'))

    context = {
        'products':         page,
        'categories':       Category.objects.filter(is_active=True, parent=None),
        'current_category': category_slug,
    }
    return render(request, 'catalogue/product_list.html', context)


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, status='active')
    product.increment_views()

    price_records = product.price_records.select_related('market').order_by('-recorded_at')[:30]

    chart_data = [
        {
            'date':   r.recorded_at.strftime('%Y-%m-%d %H:%M'),
            'price':  float(r.price),
            'market': r.market.name,
        }
        for r in reversed(list(price_records))
    ]

    reviews = product.reviews.filter(is_approved=True).select_related('user')
    similar = Product.objects.filter(
        category=product.category, status='active'
    ).exclude(pk=product.pk)[:4]

    context = {
        'product':         product,
        'price_records':   price_records,
        'chart_data':      chart_data,
        'reviews':         reviews,
        'similar_products': similar,
    }
    return render(request, 'catalogue/product_detail.html', context)


def search(request):
    query    = request.GET.get('q', '').strip()
    products = Product.objects.none()

    if query:
        search_query = SearchQuery(query, config='french')
        products = Product.objects.filter(status='active').annotate(
            rank=SearchRank('search_vector', search_query)
        ).filter(
            Q(search_vector=search_query) |
            Q(name__icontains=query) |
            Q(description__icontains=query)
        ).order_by('-rank')

    paginator = Paginator(products, 20)
    page      = paginator.get_page(request.GET.get('page'))

    return render(request, 'catalogue/search.html', {'products': page, 'query': query})


def get_or_create_cart(request):
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
    else:
        session_id = request.session.session_key
        if not session_id:
            request.session.create()
            session_id = request.session.session_key
        cart, _ = Cart.objects.get_or_create(session_id=session_id, user=None)
    return cart


def cart_detail(request):
    cart = get_or_create_cart(request)
    return render(request, 'catalogue/cart.html', {'cart': cart})


@require_POST
def cart_add(request, product_id):
    product  = get_object_or_404(Product, pk=product_id, status='active')
    cart     = get_or_create_cart(request)
    quantity = int(request.POST.get('quantity', 1))

    item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        item.quantity += quantity
    else:
        item.quantity = quantity
    item.save()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'item_count': cart.item_count, 'total': float(cart.total)})

    messages.success(request, f'"{product.name}" ajouté au panier.')
    return redirect('catalogue:cart')


@require_POST
def cart_remove(request, item_id):
    cart = get_or_create_cart(request)
    CartItem.objects.filter(id=item_id, cart=cart).delete()
    messages.info(request, 'Article retiré du panier.')
    return redirect('catalogue:cart')


def cart_processor(request):
    try:
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        else:
            cart = Cart.objects.filter(session_id=request.session.session_key).first()
        count = cart.item_count if cart else 0
    except Exception:
        count = 0
    return {'cart_item_count': count}


@login_required
def seller_dashboard(request):
    if not request.user.is_seller:
        messages.error(request, 'Accès réservé aux vendeurs.')
        return redirect('catalogue:home')
    products = Product.objects.filter(seller=request.user)
    return render(request, 'catalogue/seller_dashboard.html', {'products': products})


@login_required
def product_create(request):
    if not request.user.is_seller:
        messages.error(request, 'Accès réservé aux vendeurs.')
        return redirect('catalogue:home')
    if request.method == 'POST':
        from .forms import ProductForm
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.save()
            if request.FILES.get('image'):
                from .models import ProductImage
                ProductImage.objects.create(
                    product=product,
                    image=request.FILES['image'],
                    is_main=True,
                )
            messages.success(request, f'Produit "{product.name}" créé avec succès !')
            return redirect('catalogue:seller_dashboard')
    else:
        from .forms import ProductForm
        form = ProductForm()
    return render(request, 'catalogue/product_create.html', {'form': form})


@login_required
def upload_product_image(request, product_id):
    product = get_object_or_404(Product, id=product_id, seller=request.user)
    if request.method == 'POST' and request.FILES.get('image'):
        from .models import ProductImage
        ProductImage.objects.create(
            product=product,
            image=request.FILES['image'],
            alt_text=request.POST.get('alt_text', product.name),
            is_main=not product.images.exists(),
        )
        messages.success(request, 'Photo ajoutée !')
        return redirect('catalogue:product_detail', slug=product.slug)
    return render(request, 'catalogue/upload_image.html', {'product': product})