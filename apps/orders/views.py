"""
Scrafit — Vues Orders complètes
Checkout robuste avec gestion stock + historique commandes
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import Order, OrderItem, Shipment
from apps.catalogue.views import get_or_create_cart
from apps.users.models import Address


@login_required
def checkout(request):
    cart = get_or_create_cart(request)
    if cart.item_count == 0:
        messages.warning(request, 'Votre panier est vide.')
        return redirect('catalogue:cart')

    addresses = request.user.addresses.all()

    if request.method == 'POST':
        address_id = request.POST.get('address_id')
        new_street = request.POST.get('new_street', '').strip()

        # Utiliser adresse existante ou créer une nouvelle
        if address_id:
            try:
                addr = Address.objects.get(id=address_id, user=request.user)
            except Address.DoesNotExist:
                messages.error(request, 'Adresse invalide.')
                return redirect('orders:checkout')
        elif new_street:
            addr = Address.objects.create(
                user=request.user,
                label='Livraison',
                recipient=request.user.get_full_name() or request.user.username,
                phone=request.POST.get('new_phone', ''),
                street=new_street,
                city=request.POST.get('new_city', 'Ouagadougou'),
                is_default=not addresses.exists(),
            )
        else:
            messages.error(request, 'Veuillez choisir ou entrer une adresse.')
            return redirect('orders:checkout')

        # Vérifier le stock avant de créer la commande
        for item in cart.items.select_related('product'):
            if item.product.stock < item.quantity:
                messages.error(
                    request,
                    f'Stock insuffisant pour "{item.product.name}" '
                    f'(disponible: {item.product.stock}).'
                )
                return redirect('catalogue:cart')

        delivery_fee = _calculate_delivery_fee(addr.city)
        subtotal = cart.total

        order = Order.objects.create(
            user=request.user,
            delivery_name=addr.recipient,
            delivery_phone=addr.phone,
            delivery_street=addr.street,
            delivery_city=addr.city,
            delivery_country=addr.country,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total=subtotal + delivery_fee,
            notes=request.POST.get('notes', ''),
        )

        for item in cart.items.select_related('product'):
            OrderItem.objects.create(
                order=order,
                product_id=item.product.id,
                product_name=item.product.name,
                product_sku=item.product.sku,
                unit_price=item.product.price,
                quantity=item.quantity,
            )
            # Décrémenter stock
            item.product.__class__.objects.filter(pk=item.product.pk).update(
                stock=item.product.stock - item.quantity
            )

        cart.items.all().delete()
        messages.success(request, f'Commande #{order.reference} créée !')
        return redirect('payments:initiate', order_id=order.id)

    context = {
        'cart': cart,
        'addresses': addresses,
        'delivery_fees': {
            'Ouagadougou': 1000,
            'Bobo-Dioulasso': 2000,
            'Autre': 3000,
        }
    }
    return render(request, 'orders/checkout.html', context)


def _calculate_delivery_fee(city):
    fees = {
        'ouagadougou': 1000,
        'bobo-dioulasso': 2000,
        'koudougou': 2500,
        'banfora': 3000,
        'ouahigouya': 3000,
    }
    return fees.get(city.lower().strip(), 3000)


@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'orders/order_list.html', {'orders': orders})


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'orders/order_detail.html', {'order': order})


@login_required
def order_cancel(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if order.status == 'pending':
        order.status = 'cancelled'
        order.save(update_fields=['status'])
        # Remettre le stock
        for item in order.items.all():
            from apps.catalogue.models import Product
            Product.objects.filter(id=item.product_id).update(
                stock=item.quantity
            )
        messages.success(request, f'Commande #{order.reference} annulée.')
    else:
        messages.error(request, 'Cette commande ne peut plus être annulée.')
    return redirect('orders:detail', order_id=order.id)