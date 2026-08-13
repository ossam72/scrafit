"""
Moteur de recommandation produit — basé sur les vraies données de vente.
Aucune donnée fictive, aucun ML complexe : des agrégations SQL simples
et rapides, qui s'améliorent automatiquement à mesure que l'historique grandit.
"""

from django.db.models import Count, Sum
from apps.orders.models import OrderItem, Order


def frequently_bought_together(product_id, limit=4):
    """
    Produits achetés dans les mêmes commandes que ce produit.
    Ex: quelqu'un achète un téléphone -> on suggère une coque, un chargeur.
    """
    order_ids = (
        OrderItem.objects
        .filter(product_id=product_id)
        .exclude(order__status__in=['cancelled', 'refunded'])
        .values_list('order_id', flat=True)
    )

    co_purchased = (
        OrderItem.objects
        .filter(order_id__in=order_ids)
        .exclude(product_id=product_id)
        .values('product_id', 'product_name')
        .annotate(times_bought_together=Count('order_id', distinct=True))
        .order_by('-times_bought_together')[:limit]
    )

    return list(co_purchased)


def top_products_for_customer(user_id, limit=4):
    """
    Recommandations personnalisées : produits populaires dans les catégories
    déjà achetées par ce client, qu'il n'a pas encore commandés.
    """
    from apps.catalogue.models import Product

    purchased_product_ids = (
        OrderItem.objects
        .filter(order__user_id=user_id)
        .exclude(order__status__in=['cancelled', 'refunded'])
        .values_list('product_id', flat=True)
        .distinct()
    )

    purchased_categories = (
        Product.objects
        .filter(id__in=purchased_product_ids)
        .values_list('category_id', flat=True)
        .distinct()
    )

    recommendations = (
        Product.objects
        .filter(category_id__in=purchased_categories, status='active')
        .exclude(id__in=purchased_product_ids)
        .select_related('category')
        .prefetch_related('images')
        .order_by('-views_count')[:limit]
    )

    return list(recommendations)


def trending_products(city=None, limit=6):
    """
    Produits les plus vendus récemment (30 derniers jours), optionnellement
    filtrés par ville de livraison — utile pour du contenu WhatsApp local.
    """
    from django.utils import timezone
    from datetime import timedelta

    since = timezone.now() - timedelta(days=30)

    qs = OrderItem.objects.filter(
        order__created_at__gte=since,
    ).exclude(order__status__in=['cancelled', 'refunded'])

    if city:
        qs = qs.filter(order__delivery_city__iexact=city)

    trending = (
        qs.values('product_id', 'product_name')
        .annotate(total_sold=Sum('quantity'))
        .order_by('-total_sold')[:limit]
    )

    return list(trending)