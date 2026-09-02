def cart_processor(request):
    try:
        from apps.catalogue.models import Cart
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        else:
            cart = Cart.objects.filter(session_id=request.session.session_key).first()
        count = cart.item_count if cart else 0
    except Exception:
        count = 0
    return {'cart_item_count': count}

def header_categories_processor(request):
    from apps.catalogue.models import Category
    categories = Category.objects.filter(
        is_active=True, is_featured=True, parent=None
    ).order_by('order', 'name')[:10]
    return {'header_categories': categories}

def location_processor(request):
    address = request.session.get('address')
    city = request.session.get('city')
    if not address and request.user.is_authenticated:
        address = request.user.address
        city = city or request.user.city
    return {'user_location': address or city}


