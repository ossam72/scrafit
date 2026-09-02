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
from django.urls import reverse
from decimal import Decimal
from urllib.parse import quote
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
    ProductImage, ResellerLink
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

    reviews = product.reviews.filter(is_approved=True).select_related('user').prefetch_related('images')

    rating_avg = reviews.aggregate(avg=Avg('rating'))['avg']
    rating_count = reviews.count()
    rating_breakdown = []
    for star in [5, 4, 3, 2, 1]:
        count = reviews.filter(rating=star).count()
        pct = int(count / rating_count * 100) if rating_count else 0
        rating_breakdown.append({'star': star, 'count': count, 'pct': pct})

    similar = Product.objects.filter(
        category=product.category, status='active'
    ).exclude(pk=product.pk)[:4]

    can_review = False
    if request.user.is_authenticated:
        from apps.orders.models import OrderItem
        has_delivered = OrderItem.objects.filter(
            product_id=product.id, order__user=request.user, order__status='delivered'
        ).exists()
        already_reviewed = Review.objects.filter(product=product, user=request.user).exists()
        can_review = has_delivered and not already_reviewed

    # ── Suivi réel + recommandations — AVANT le return, sinon jamais exécuté ──
    from apps.analytics.middleware import log_event
    from apps.analytics.models import ActivityEvent
    log_event(request, ActivityEvent.EventType.PRODUCT_VIEW, metadata={
        'product_id': str(product.id),
        'category_id': product.category_id,
    })

    from apps.catalogue.recommendations import get_recommendations
    recommended_products, is_personalized = get_recommendations(request, limit=8)

    context = {
        'product':          product,
        'price_records':    price_records,
        'chart_data':       chart_data,
        'reviews':          reviews,
        'rating_avg':       rating_avg,
        'rating_count':     rating_count,
        'rating_breakdown': rating_breakdown,
        'similar_products': similar,
        'product_url':      request.build_absolute_uri(product.get_absolute_url()),
        'can_review':       can_review,
        'recommended_products': recommended_products,
        'is_personalized':  is_personalized,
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

    if request.POST.get('buy_now') == '1':
        return redirect('orders:checkout')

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


@require_POST
def set_geolocation(request):
    """
    Reçoit lat/lng + adresse déjà résolue côté navigateur (via reverse-geocoding)
    et les enregistre en session + sur le profil utilisateur si connecté.
    Appelé en AJAX depuis le header (bouton « Utiliser ma position actuelle »).
    """
    import json
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'ok': False, 'error': 'payload invalide'}, status=400)

    lat = data.get('latitude')
    lng = data.get('longitude')
    address = (data.get('address') or '').strip()
    city = (data.get('city') or '').strip()

    if lat is None or lng is None:
        return JsonResponse({'ok': False, 'error': 'coordonnées manquantes'}, status=400)

    request.session['latitude'] = lat
    request.session['longitude'] = lng
    request.session['address'] = address
    if city:
        request.session['city'] = city

    if request.user.is_authenticated:
        request.user.latitude = lat
        request.user.longitude = lng
        if address:
            request.user.address = address
        if city:
            request.user.city = city
        request.user.location_updated = timezone.now()
        request.user.save(update_fields=['latitude', 'longitude', 'address', 'city', 'location_updated'])

    return JsonResponse({'ok': True, 'address': address, 'city': city})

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
        from apps.users.alerts import create_alert
        from apps.users.models import Alert
        for p in group.participants.select_related('user').all():
            create_alert(
                user=p.user, alert_type=Alert.AlertType.GROUP_BUY_CONFIRMED,
                title='Groupement confirmé !',
                body=f'{group.product.name} — finalise ta commande au prix groupé',
                link_url=f'/groupements/{group.id}/',
            )
        messages.success(request, "🎉 Seuil atteint ! Le groupement est confirmé — finalise ta commande pour profiter du prix groupé.")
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
def group_buy_checkout(request, group_id):
    """
    Une fois le groupement confirmé (seuil atteint), chaque participant finalise
    SA propre commande au prix groupé : adresse de livraison + paiement séquestré,
    exactement comme une commande normale. Zéro argent ne bouge avant cette étape —
    et une fois payé, c'est protégé par le même système d'escrow que le reste de
    Polyraaga (le vendeur n'est payé qu'après confirmation de réception).
    """
    from apps.orders.models import Order, OrderItem
    from apps.users.models import Address

    group = get_object_or_404(GroupBuy, id=group_id)
    participant = get_object_or_404(GroupBuyParticipant, group_buy=group, user=request.user)

    if group.status != 'confirmed':
        messages.info(request, "Ce groupement n'est pas encore confirmé.")
        return redirect('catalogue:group_buy_detail', group_id=group_id)

    # Une commande déjà créée pour ce participant sur ce groupe ? On y renvoie directement.
    existing_order = Order.objects.filter(
        user=request.user, notes__icontains=f'GROUPBUY-{group.id}'
    ).exclude(status='cancelled').first()
    if existing_order:
        return redirect('payments:payment', order_id=existing_order.id)

    addresses = Address.objects.filter(user=request.user)

    if request.method == 'POST':
        address_id = request.POST.get('address_id')
        address = addresses.filter(id=address_id).first()
        if not address:
            messages.error(request, "Choisis une adresse de livraison valide.")
        else:
            subtotal = group.unit_price_group * participant.quantity
            order = Order.objects.create(
                user=request.user,
                delivery_name=address.recipient,
                delivery_phone=address.phone,
                delivery_street=address.street,
                delivery_city=address.city,
                delivery_country=address.country,
                subtotal=subtotal,
                delivery_fee=0,
                total=subtotal,
                notes=f'GROUPBUY-{group.id} — {group.product.name} x{participant.quantity} (prix groupé)',
            )
            OrderItem.objects.create(
                order=order,
                product_id=group.product.id,
                product_name=group.product.name,
                product_sku=getattr(group.product, 'sku', ''),
                unit_price=group.unit_price_group,
                quantity=participant.quantity,
            )
            from apps.orders.notifications import notify_sellers_new_order
            notify_sellers_new_order(order)
            return redirect('payments:payment', order_id=order.id)

    context = {
        'group': group,
        'participant': participant,
        'addresses': addresses,
        'amount_due': group.unit_price_group * participant.quantity,
    }
    return render(request, 'catalogue/group_buy_checkout.html', context)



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
@require_POST
def submit_review(request, product_id):
    """
    Libre-service : seul un client ayant réellement reçu ce produit peut
    laisser un avis — verified_purchase est donc TOUJOURS vrai ici, pas
    besoin de le vérifier séparément. Modération a posteriori (is_approved)
    pour éviter le spam, mais la soumission elle-même ne demande rien à
    personne.
    """
    from apps.orders.models import OrderItem

    product = get_object_or_404(Product, id=product_id, status='active')

    has_delivered_purchase = OrderItem.objects.filter(
        product_id=product.id,
        order__user=request.user,
        order__status='delivered',
    ).exists()

    if not has_delivered_purchase:
        messages.error(request, "Tu dois avoir reçu ce produit pour laisser un avis.")
        return redirect('catalogue:product_detail', slug=product.slug)

    if Review.objects.filter(product=product, user=request.user).exists():
        messages.info(request, "Tu as déjà laissé un avis pour ce produit.")
        return redirect('catalogue:product_detail', slug=product.slug)

    rating = int(request.POST.get('rating', 5))
    comment = request.POST.get('comment', '').strip()

    if not comment:
        messages.error(request, "Écris un petit commentaire pour ton avis.")
        return redirect('catalogue:product_detail', slug=product.slug)

    review = Review.objects.create(
        product=product,
        user=request.user,
        rating=max(1, min(5, rating)),
        title=request.POST.get('title', '').strip(),
        comment=comment,
        verified_purchase=True,
        is_approved=False,
    )

    from .models import ReviewImage
    for img in request.FILES.getlist('photos')[:5]:
        ReviewImage.objects.create(review=review, image=img)

    messages.success(request, "Merci pour ton avis ! Il sera visible après vérification rapide.")
    return redirect('catalogue:product_detail', slug=product.slug)


@login_required
def wishlist_page(request):
    """Page mes intentions d'achat."""
    items = WishlistItem.objects.filter(
        user=request.user
    ).select_related('product', 'product__category').prefetch_related('product__images')
    return render(request, 'catalogue/wishlist.html', {'items': items})


def our_story(request):
    """
    Page « Notre histoire » — pointée depuis le champ de soutien étudiant
    au moment du paiement. Contenu à compléter avec les vraies photos et
    témoignages de l'équipe fondatrice (voir templates/catalogue/our_story.html).
    """
    return render(request, 'catalogue/our_story.html')

@login_required
def reseller_share(request, product_id):
    """
    Génère (ou récupère) le lien de revente de CET utilisateur pour CE
    produit, puis ouvre WhatsApp avec un message pré-rempli — sans prix,
    sans jamais mentionner Polyraaga — exactement le principe de confiance
    de Meesho : le client ne voit qu'un produit recommandé par quelqu'un
    qu'il connaît, jamais une plateforme.
    """
    product = get_object_or_404(Product, id=product_id, status='active')

    link, _created = ResellerLink.objects.get_or_create(
        reseller=request.user, product=product
    )

    share_url = request.build_absolute_uri(
        reverse('catalogue:reseller_redirect', args=[link.code])
    )

    lines = [product.name, '']
    if product.category:
        lines.append(f"Catégorie : {product.category.name}")
    if product.unit:
        lines.append(f"Unité : {product.unit}")
    lines.append('')
    if product.description:
        lines.append(product.description[:300])
    lines.append('')
    lines.append(f"Voir les photos : {share_url}")
    lines.append('')
    lines.append("Paiement à la livraison possible. Retours faciles.")

    message = '\n'.join(lines)

    context = {
        'product': product,
        'link': link,
        'share_url': share_url,
        'whatsapp_url': f"https://wa.me/?text={quote(message)}",
    }
    return render(request, 'catalogue/reseller_share.html', context)


def reseller_redirect(request, code):
    """Lien cliqué par un client potentiel — on compte le clic, puis on affiche le produit normalement."""
    link = get_object_or_404(ResellerLink, code=code)
    ResellerLink.objects.filter(pk=link.pk).update(clicks=django_models.F('clicks') + 1)
    return redirect('catalogue:product_detail', slug=link.product.slug)


@login_required
def my_resales(request):
    """Tableau de bord « Mes reventes » — équivalent de « Mes catalogues partagés » sur Meesho."""
    links = ResellerLink.objects.filter(reseller=request.user).select_related('product')

    from apps.orders.models import Order
    orders = Order.objects.filter(
        reseller=request.user, is_reseller_order=True
    ).order_by('-created_at')

    total_margin_earned = sum(o.margin_amount for o in orders if o.margin_paid)
    total_margin_pending = sum(o.margin_amount for o in orders if not o.margin_paid and o.status != 'cancelled')

    context = {
        'links': links,
        'orders': orders,
        'total_margin_earned': total_margin_earned,
        'total_margin_pending': total_margin_pending,
    }
    return render(request, 'catalogue/my_resales.html', context)


@login_required
def reseller_checkout(request, product_id):
    """
    Le revendeur fixe le prix qu'il va faire payer à SON client (prix
    fournisseur + sa marge), puis saisit l'adresse du client. Paiement à
    la livraison uniquement pour l'instant — c'est aussi ce que la plupart
    des revendeurs Meesho préfèrent, et ça marche sans aucune API bancaire.
    La marge est versée au revendeur automatiquement une fois la commande
    marquée livrée.
    """
    from apps.orders.models import Order, OrderItem

    product = get_object_or_404(Product, id=product_id, status='active')

    if request.method == 'POST':
        try:
            customer_price = Decimal(request.POST.get('customer_price', '0').replace(' ', ''))
        except Exception:
            customer_price = Decimal('0')

        client_name = request.POST.get('client_name', '').strip()
        client_phone = request.POST.get('client_phone', '').strip()
        client_street = request.POST.get('client_street', '').strip()
        client_city = request.POST.get('client_city', '').strip()

        errors = []
        if customer_price < product.price:
            errors.append("Le prix client ne peut pas être inférieur au prix fournisseur.")
        if not client_name or not client_phone or not client_street or not client_city:
            errors.append("Merci de remplir toutes les coordonnées du client.")

        if errors:
            for e in errors:
                messages.error(request, e)
        else:
            margin = customer_price - product.price
            order = Order.objects.create(
                user=request.user,
                delivery_name=client_name,
                delivery_phone=client_phone,
                delivery_street=client_street,
                delivery_city=client_city,
                subtotal=product.price,
                delivery_fee=0,
                total=customer_price,
                is_reseller_order=True,
                reseller=request.user,
                margin_amount=margin,
                status='confirmed',
                notes=f'Revente — {request.user} pour {client_name}',
            )
            OrderItem.objects.create(
                order=order,
                product_id=product.id,
                product_name=product.name,
                product_sku=getattr(product, 'sku', ''),
                unit_price=product.price,
                quantity=1,
            )
            link = ResellerLink.objects.filter(reseller=request.user, product=product).first()
            if link:
                ResellerLink.objects.filter(pk=link.pk).update(
                    orders_count=django_models.F('orders_count') + 1
                )
            from apps.orders.notifications import notify_sellers_new_order
            notify_sellers_new_order(order)
            messages.success(request, f"Commande créée pour {client_name} ! Ta marge de {margin:.0f} FCFA sera versée dès la livraison confirmée.")
            return redirect('catalogue:my_resales')

    return render(request, 'catalogue/reseller_checkout.html', {'product': product})