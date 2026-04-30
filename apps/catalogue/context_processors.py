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
