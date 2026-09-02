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


# ──────────────────────────────────────────────────────────────
# Orchestrateur pour la page d'accueil — combine les deux signaux
# réels disponibles, du plus fort au plus faible :
#   1. Achats du client (top_products_for_customer) — signal le plus fort
#   2. Catégories consultées récemment (ActivityEvent, vues produits) —
#      utile pour un client qui navigue mais n'a pas encore acheté
#   3. Tendance générale par popularité (views_count) — repli honnête
#      pour un visiteur totalement inconnu, jamais un choix arbitraire
# ──────────────────────────────────────────────────────────────

def get_recommendations(request, limit=8):
    """
    Retourne (liste_de_Product, est_personnalisé: bool) pour la page
    d'accueil. Priorise toujours le signal le plus fiable disponible.
    """
    from apps.catalogue.models import Product

    # 1) Signal le plus fort : historique d'achats réel
    if request.user.is_authenticated:
        purchased_qs = top_products_for_customer(request.user.id, limit=limit)
        if len(purchased_qs) >= 4:
            return purchased_qs, True

    # 2) Signal intermédiaire : catégories consultées récemment (vues)
    from datetime import timedelta
    from django.utils import timezone
    from apps.analytics.models import ActivityEvent

    since = timezone.now() - timedelta(days=60)
    if request.user.is_authenticated:
        events = ActivityEvent.objects.filter(
            user=request.user, event_type=ActivityEvent.EventType.PRODUCT_VIEW, created_at__gte=since,
        )
    else:
        session_key = request.session.session_key
        events = (
            ActivityEvent.objects.filter(
                session_key=session_key, event_type=ActivityEvent.EventType.PRODUCT_VIEW, created_at__gte=since,
            )
            if session_key else ActivityEvent.objects.none()
        )

    category_ids = [e.metadata.get('category_id') for e in events if e.metadata.get('category_id')]
    already_viewed_ids = {e.metadata.get('product_id') for e in events if e.metadata.get('product_id')}

    if category_ids:
        from collections import Counter
        top_categories = [cat for cat, _ in Counter(category_ids).most_common(5)]
        products = (
            Product.objects.filter(status='active', category_id__in=top_categories)
            .exclude(id__in=[pid for pid in already_viewed_ids if pid])
            .order_by('-views_count')[:limit]
        )
        if products.count() >= 4:
            return list(products), True

    # 3) Repli : tendance réelle par popularité, pas un choix arbitraire
    trending = Product.objects.filter(status='active').order_by('-views_count')[:limit]
    return list(trending), False