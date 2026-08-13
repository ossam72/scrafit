"""
Scrafit — Analytics
Endpoint unique et optimisé : une seule requête réseau renvoie tout le
nécessaire pour le dashboard (overview, courbe de revenu, top produits,
répartition des statuts). Toutes les agrégations sont faites en base
(Sum/Count/Avg), jamais en boucle Python.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Sum, Count, Avg, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

# ⚠️ adapte ce chemin si ton app orders a un autre nom d'import
from apps.orders.models import Order, OrderItem

User = get_user_model()

ACTIVE_STATUSES_EXCLUDE = ['cancelled', 'refunded']

STATUS_LABELS = {
    'pending': 'En attente',
    'confirmed': 'Confirmée',
    'processing': 'En traitement',
    'shipped': 'Expédiée',
    'delivered': 'Livrée',
    'cancelled': 'Annulée',
    'refunded': 'Remboursée',
}


class AnalyticsDashboardAPIView(APIView):
    """
    GET /api/v1/analytics/dashboard/?period=30
    period en jours (7, 30, 90...). Défaut 30.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        period = int(request.query_params.get('period', 30))
        now = timezone.now()
        since = now - timedelta(days=period)
        previous_since = since - timedelta(days=period)

        valid_orders = Order.objects.exclude(status__in=ACTIVE_STATUSES_EXCLUDE)

        # ── Overview (période actuelle) ──
        current = valid_orders.filter(created_at__gte=since).aggregate(
            revenue=Sum('total'),
            count=Count('id'),
            avg_value=Avg('total'),
        )
        current_revenue = current['revenue'] or 0
        current_count = current['count'] or 0
        current_avg = current['avg_value'] or 0

        # ── Overview (période précédente, pour le % d'évolution) ──
        previous = valid_orders.filter(
            created_at__gte=previous_since, created_at__lt=since
        ).aggregate(revenue=Sum('total'), count=Count('id'))
        previous_revenue = previous['revenue'] or 0
        previous_count = previous['count'] or 0

        def pct_change(curr, prev):
            if not prev:
                return 100.0 if curr else 0.0
            return round(((curr - prev) / prev) * 100, 1)

        new_customers = User.objects.filter(
            role=User.Role.BUYER, date_joined__gte=since
        ).count()
        previous_new_customers = User.objects.filter(
            role=User.Role.BUYER, date_joined__gte=previous_since, date_joined__lt=since
        ).count()

        overview = {
            'revenue': float(current_revenue),
            'revenue_change_pct': pct_change(current_revenue, previous_revenue),
            'orders_count': current_count,
            'orders_change_pct': pct_change(current_count, previous_count),
            'avg_order_value': round(float(current_avg), 2),
            'new_customers': new_customers,
            'new_customers_change_pct': pct_change(new_customers, previous_new_customers),
        }

        # ── Courbe de revenu par jour (jours manquants comblés à 0) ──
        daily_qs = (
            valid_orders.filter(created_at__gte=since)
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(revenue=Sum('total'), count=Count('id'))
            .order_by('day')
        )
        daily_map = {row['day']: row for row in daily_qs}

        timeline = []
        for i in range(period):
            day = (since + timedelta(days=i)).date()
            row = daily_map.get(day)
            timeline.append({
                'date': day.isoformat(),
                'revenue': float(row['revenue']) if row else 0,
                'orders': row['count'] if row else 0,
            })

        # ── Top produits (par revenu, sur la période) ──
        top_products = list(
            OrderItem.objects.filter(
                order__created_at__gte=since,
                order__status__in=[s for s in STATUS_LABELS if s not in ACTIVE_STATUSES_EXCLUDE],
            )
            .values('product_name')
            .annotate(quantity_sold=Sum('quantity'), revenue=Sum('subtotal'))
            .order_by('-revenue')[:5]
        )
        for p in top_products:
            p['revenue'] = float(p['revenue'] or 0)

        # ── Répartition par statut (toutes commandes, sur la période) ──
        status_qs = (
            Order.objects.filter(created_at__gte=since)
            .values('status')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
        status_distribution = [
            {
                'status': row['status'],
                'label': STATUS_LABELS.get(row['status'], row['status']),
                'count': row['count'],
            }
            for row in status_qs
        ]

        return Response({
            'period_days': period,
            'overview': overview,
            'timeline': timeline,
            'top_products': top_products,
            'status_distribution': status_distribution,
        })