"""
Scrafit / Polyraaga — Vues Catalogue
Home, ProductList (avec piliers), ProductDetail, Search, Cart, Seller
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, F
from django.db.models import Q, Avg, Count
from django.shortcuts import render
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
from .models import Product, Category, Cart, CartItem, Review
from .forms import ProductForm
from django.db import models
from .models import GroupBuy, GroupBuyParticipant
from django.utils import timezone
from django.db import models as django_models
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import (
    Product, Category, Cart, CartItem, Review,
    WishlistItem, GroupDemand, GroupBuy, GroupBuyParticipant,
    ProductImage
)
# ──────────────────────────────────────────────
# DISCOVERY GRID — "Découvrez par catégorie" façon Amazon
# ──────────────────────────────────────────────
def build_discovery_rows():
    """4 lignes de 4 cartes, chacune avec une mini-grille 2x2 de vrais produits."""

    def thumb_item(product):
        return {
            'url': product.get_absolute_url(),
            'image_url': product.main_image.image.url if product.main_image else None,
            'label': product.name[:28],
        }

    def card_from_pilier(pilier, title, cta_label):
        products = list(Product.objects.for_pilier(pilier).order_by('-created_at')[:4])
        return {
            'title': title,
            'items': [thumb_item(p) for p in products],
            'cta_url': f"/produits/?pilier={pilier}",
            'cta_label': cta_label,
        }

    def card_from_category(category_slug, title, cta_label, pilier='global'):
        products = list(Product.objects.filter(status='active', category__slug=category_slug)[:4])
        return {
            'title': title,
            'items': [thumb_item(p) for p in products],
            'cta_url': f"/produits/?pilier={pilier}&categorie={category_slug}",
            'cta_label': cta_label,
        }

    rows = [
        [
            card_from_category('electronique', 'Électronique', 'Explorer'),
            card_from_category('vetements', 'Mode & Vêtements', 'Découvrir'),
            card_from_pilier('meebo', 'Matériaux de construction', 'Voir les offres'),
            card_from_pilier('laafi', 'Santé & Bien-être', 'Commander'),
        ],
        [
            card_from_category('ciment-materiaux', 'Ciment & Gros œuvre', 'Voir les prix', 'meebo'),
            card_from_category('decoration', 'Décoration intérieure', 'Explorer', 'meebo'),
            card_from_category('outillage', 'Outillage professionnel', 'Découvrir', 'meebo'),
            card_from_pilier('service', 'Services & Artisans', 'Trouver un pro'),
        ],
        [
            card_from_category('sante-bien-etre', 'Médicaments essentiels', 'Commander', 'laafi'),
            card_from_category('parapharmacie', 'Parapharmacie', 'Explorer', 'laafi'),
            card_from_category('cereales', 'Céréales locales', 'Découvrir'),
            card_from_category('jus', 'Jus & Boissons', 'Voir tout'),
        ],
        [
            card_from_category('artisanat', 'Artisanat local', 'Découvrir', 'meebo'),
            card_from_category('maison-cuisine', 'Maison & Cuisine', 'Explorer'),
            card_from_pilier('global', 'Tout le catalogue', 'Voir tout'),
            card_from_category('vetements', 'Accessoires & Chaussures', 'Explorer'),
        ],
    ]

    # On ne garde que les cartes ayant au moins 1 produit — pas de mini-grille vide à l'écran
    filtered_rows = []
    for row in rows:
        non_empty = [c for c in row if c['items']]
        if non_empty:
            filtered_rows.append(non_empty)
    return filtered_rows
from .models import Product, Category, Cart, CartItem, Review, EssentialCategory, Brand


# ──────────────────────────────────────────────
# HOME
# ──────────────────────────────────────────────
def home(request):
    from apps.prices.models import PriceRecord, MarketSource

    featured   = Product.objects.filter(status='active', is_featured=True)[:8]
    categories = Category.objects.filter(is_active=True, parent=None)[:6]

    flash_products = Product.objects.filter(
        status='active', compare_price__isnull=False
    ).filter(compare_price__gt=F('price')).select_related('category')[:10]

    if not flash_products.exists():
        flash_products = Product.objects.filter(status='active').order_by('-created_at')[:10]

    recent_products = Product.objects.filter(status='active').select_related('category').order_by('-created_at')[:12]

    piliers_data = [
        ('global',  'Polyraaga',   '🌍', Product.objects.for_pilier('global').order_by('-created_at')[:10]),
        ('meebo',   'PolyMeebo',   '🏗️', Product.objects.for_pilier('meebo')[:10]),
        ('laafi',   'PolyMinute',  '⚡', Product.objects.for_pilier('laafi')[:10]),
        ('riibo',   'PolyRiibo',   '🛒', Product.objects.for_pilier('riibo')[:10]),
        ('service', 'Polyservice', '🛠️', Product.objects.for_pilier('service')[:10]),
        ('travel',  'PolyTravel',  '✈️', Product.objects.for_pilier('travel')[:10]),
    ]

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
        'flash_products':      flash_products,
        'recent_products':     recent_products,
        'piliers_data':        piliers_data,
        'discovery_rows':      build_discovery_rows(),
        'latest_prices':       latest_prices,
        'ticker_prices':       ticker_prices,
        'essentials':          essentials,
        'brands':              brands,
        'products_count':      Product.objects.filter(status='active').count(),
        'markets_count':       MarketSource.objects.filter(is_active=True).count(),
        'price_records_count': PriceRecord.objects.count(),
    }
    return render(request, 'catalogue/home.html', context)


# ──────────────────────────────────────────────
# PRODUCT LIST (catalogue par pilier)
# ──────────────────────────────────────────────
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
    products = Product.objects.filter(status='active').select_related('category').prefetch_related('images', 'brands')

    # ── Filtres ──
    pilier = request.GET.get('pilier')
    if pilier:
        products = products.filter(pilier=pilier)

    categorie = request.GET.get('categorie')
    if categorie:
        products = products.filter(category__slug=categorie)

    q = request.GET.get('q')
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))

    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)

    brand_slug = request.GET.getlist('marque')
    if brand_slug:
        products = products.filter(brands__slug__in=brand_slug).distinct()

    min_rating = request.GET.get('note')
    if min_rating:
        products = products.annotate(rating_avg=Avg('reviews__rating')).filter(rating_avg__gte=min_rating)

    if request.GET.get('promo'):
        products = products.filter(compare_price__isnull=False)

    # ── Tri ──
    sort = request.GET.get('tri', 'recent')
    sort_map = {
        'recent': '-created_at',
        'prix_asc': 'price',
        'prix_desc': '-price',
        'popularite': '-views_count',
    }
    products = products.order_by(sort_map.get(sort, '-created_at'))

    # ── Pagination ──
    paginator = Paginator(products, 24)
    page_obj = paginator.get_page(request.GET.get('page'))

    # ── Données pour la sidebar filtres ──
    categories = Category.objects.filter(is_active=True).order_by('name')
    brands = Brand.objects.filter(is_official=True).order_by('name')

    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'total_count': paginator.count,
        'categories': categories,
        'brands': brands,
        'active_pilier': pilier,
        'active_categorie': categorie,
        'active_sort': sort,
        'active_min_price': min_price,
        'active_max_price': max_price,
        'active_brands': brand_slug,
    }
    return render(request, 'catalogue/product_list.html', context)
# ──────────────────────────────────────────────
# PRODUCT DETAIL
# ──────────────────────────────────────────────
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
        'product':          product,
        'price_records':    price_records,
        'chart_data':       chart_data,
        'reviews':          reviews,
        'similar_products': similar,
    }
    return render(request, 'catalogue/product_detail.html', context)


# ──────────────────────────────────────────────
# SEARCH
# ──────────────────────────────────────────────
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


# ──────────────────────────────────────────────
# CART
# ──────────────────────────────────────────────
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


@require_POST
def cart_update(request, item_id):
    cart = get_or_create_cart(request)
    item = get_object_or_404(CartItem, id=item_id, cart=cart)
    quantity = int(request.POST.get('quantity', 1))

    if quantity <= 0:
        item.delete()
        message = 'Article retiré du panier.'
    else:
        quantity = min(quantity, item.product.stock) if item.product.stock > 0 else quantity
        item.quantity = quantity
        item.save()
        message = 'Quantité mise à jour.'

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        cart.refresh_from_db()
        return JsonResponse({
            'item_count': cart.item_count,
            'cart_total': float(cart.total),
            'item_subtotal': float(item.subtotal) if quantity > 0 else 0,
            'item_id': item_id,
        })

    messages.info(request, message)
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


# ──────────────────────────────────────────────
# SELLER
# ──────────────────────────────────────────────
@login_required
def seller_dashboard(request):
    if not request.user.is_seller:
        messages.error(request, 'Accès réservé aux vendeurs.')
        return redirect('catalogue:home')

    products = Product.objects.filter(seller=request.user)

    total_views   = products.aggregate(v=models.Sum('views_count'))['v'] or 0
    total_revenue = 0
    total_orders  = 0

    return render(request, 'catalogue/seller_dashboard.html', {
        'products':      products,
        'total_views':   total_views,
        'total_revenue': total_revenue,
        'total_orders':  total_orders,
    })

@login_required
def product_create(request):
    if not request.user.is_seller:
        messages.error(request, 'Accès réservé aux vendeurs.')
        return redirect('catalogue:home')

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.save()

            from .models import ProductImage
            images = request.FILES.getlist('images')
            for index, img_file in enumerate(images):
                ProductImage.objects.create(
                    product=product,
                    image=img_file,
                    is_main=(index == 0),
                    order=index,
                )

            messages.success(request, f'Produit "{product.name}" créé avec succès ({len(images)} photo(s)) !')
            return redirect('catalogue:seller_dashboard')
    else:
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


# ──────────────────────────────────────────────
# VENTES FLASH
# ──────────────────────────────────────────────
def ventes_flash(request):
    produits = Product.objects.filter(
        status='active',
        compare_price__isnull=False,
    ).filter(
        compare_price__gt=F('price')
    ).select_related('category').prefetch_related('images').order_by('-created_at')[:12]

    if not produits.exists():
        produits = Product.objects.filter(status='active').select_related('category').order_by('-created_at')[:12]

    return render(request, 'catalogue/ventes_flash.html', {'produits': produits})


# ──────────────────────────────────────────────
# LOCALISATION
# ──────────────────────────────────────────────
def set_location(request):
    if request.method == 'POST':
        city = request.POST.get('city')
        if city:
            request.session['city'] = city
            if request.user.is_authenticated:
                request.user.city = city
                request.user.save(update_fields=['city'])
            messages.success(request, f'Localisation mise à jour : {city}')
    return redirect(request.META.get('HTTP_REFERER', 'catalogue:home'))

# ── POLYMEEBO — Groupements d'achat ─────────────────────────────

def group_buy_list(request):
    """Liste des groupements ouverts par ville."""
    city = request.session.get('city', 'Ouagadougou')
    groups = GroupBuy.objects.filter(
        status='collecting',
        city=city,
    ).select_related('product').prefetch_related('participants').order_by('-created_at')

    context = {
        'groups': groups,
        'city': city,
    }
    return render(request, 'catalogue/group_buy_list.html', context)


def group_buy_detail(request, group_id):
    """Détail d'un groupement + bouton rejoindre."""
    group = get_object_or_404(GroupBuy, id=group_id)
    already_joined = False
    user_participation = None

    if request.user.is_authenticated:
        user_participation = GroupBuyParticipant.objects.filter(
            group_buy=group, user=request.user
        ).first()
        already_joined = user_participation is not None

    participants = group.participants.select_related('user').order_by('joined_at')

    context = {
        'group': group,
        'already_joined': already_joined,
        'user_participation': user_participation,
        'participants': participants,
    }
    return render(request, 'catalogue/group_buy_detail.html', context)


@login_required
@require_POST
def group_buy_join(request, group_id):
    """Rejoindre un groupement d'achat."""
    group = get_object_or_404(GroupBuy, id=group_id)

    if not group.is_open:
        messages.error(request, "Ce groupement est fermé ou complet.")
        return redirect('catalogue:group_buy_detail', group_id=group_id)

    quantity = max(1, int(request.POST.get('quantity', 1)))

    participant, created = GroupBuyParticipant.objects.get_or_create(
        group_buy=group,
        user=request.user,
        defaults={
            'quantity': quantity,
            'phone': request.POST.get('phone', ''),
        }
    )

    if not created:
        messages.info(request, "Vous participez déjà à ce groupement.")
        return redirect('catalogue:group_buy_detail', group_id=group_id)

    # Mise à jour atomique du compteur
    GroupBuy.objects.filter(pk=group.pk).update(
        current_qty=django_models.F('current_qty') + quantity
    )
    group.refresh_from_db()

    # Vérification automatique du seuil
    confirmed = group.check_and_confirm()

    if confirmed:
        messages.success(request, f"🎉 Seuil atteint ! Le groupement est confirmé. Vous serez contacté sous peu.")
    else:
        messages.success(request, f"✅ Vous avez rejoint le groupement ! Plus que {group.remaining_spots} place(s) pour déclencher le prix groupé.")

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'current_qty': group.current_qty,
            'target_qty': group.target_qty,
            'progress': group.progress_percent,
            'confirmed': confirmed,
            'remaining': group.remaining_spots,
        })

    return redirect('catalogue:group_buy_detail', group_id=group_id)


@login_required
@require_POST
def group_buy_leave(request, group_id):
    """Quitter un groupement."""
    group = get_object_or_404(GroupBuy, id=group_id)
    participant = GroupBuyParticipant.objects.filter(group_buy=group, user=request.user).first()

    if participant and group.status == 'collecting':
        qty = participant.quantity
        participant.delete()
        GroupBuy.objects.filter(pk=group.pk).update(
            current_qty=django_models.F('current_qty') - qty
        )
        messages.info(request, "Vous avez quitté le groupement.")

    return redirect('catalogue:group_buy_detail', group_id=group_id)



@login_required
@require_POST
def wishlist_toggle(request, product_id):
    """
    Toggle intention d'achat.
    Retourne JSON : { added, count, group_status }
    """
    product = get_object_or_404(Product, pk=product_id, status='active')
    city    = (
        getattr(request.user, 'city', None)
        or request.session.get('city', 'Ouagadougou')
    )

    item, created = WishlistItem.objects.get_or_create(
        user=request.user, product=product,
        defaults={'city': city}
    )

    if not created:
        item.delete()
        added = False
    else:
        added = True

    count = WishlistItem.objects.filter(product=product, city=city).count()

    # Statut du groupe
    demand = GroupDemand.objects.filter(
        product=product, city=city,
        status__in=['forming', 'active']
    ).first()

    group_data = None
    if demand:
        group_data = {
            'status':       demand.status,
            'count':        demand.current_count,
            'threshold':    demand.threshold,
            'progress':     demand.progress_pct,
            'remaining':    demand.remaining,
            'group_price':  str(demand.group_price) if demand.group_price else None,
            'discount_pct': demand.discount_pct,
        }

    return JsonResponse({
        'added':        added,
        'count':        count,
        'group':        group_data,
        'message':      'Ajouté au groupe' if added else 'Retiré du groupe',
    })


@login_required
def wishlist_page(request):
    """Page mes intentions d'achat."""
    items = WishlistItem.objects.filter(
        user=request.user
    ).select_related('product', 'product__category').prefetch_related('product__images')
    return render(request, 'catalogue/wishlist.html', {'items': items})