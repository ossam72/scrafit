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
from django.db.models.functions import TruncDate, TruncHour, TruncWeek
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

# ⚠️ adapte ce chemin si ton app orders a un autre nom d'import
from apps.orders.models import Order, OrderItem
from apps.analytics.models import ActivityEvent
from apps.analytics.middleware import count_active_now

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


def _hourly_activity(hours=24):
    now = timezone.now()
    since = now - timedelta(hours=hours)
    rows = (
        ActivityEvent.objects.filter(created_at__gte=since)
        .annotate(hour=TruncHour('created_at'))
        .values('hour')
        .annotate(count=Count('id'))
        .order_by('hour')
    )
    by_hour = {r['hour']: r['count'] for r in rows}
    timeline_data = []
    for i in range(hours, -1, -1):
        h = (now - timedelta(hours=i)).replace(minute=0, second=0, microsecond=0)
        timeline_data.append({'hour': h.strftime('%Hh'), 'count': by_hour.get(h, 0)})
    return timeline_data


def _retention_curve(cohort_weeks=6):
    now = timezone.now()
    since = now - timedelta(weeks=cohort_weeks)
    cohorts = (
        User.objects.filter(date_joined__gte=since)
        .annotate(cohort_week=TruncWeek('date_joined'))
        .values('cohort_week')
        .annotate(size=Count('id'))
        .order_by('cohort_week')
    )
    result = []
    for cohort in cohorts:
        week_start = cohort['cohort_week']
        cohort_size = cohort['size']
        if not cohort_size:
            continue
        cohort_users = User.objects.filter(
            date_joined__gte=week_start, date_joined__lt=week_start + timedelta(weeks=1)
        ).values_list('id', flat=True)
        points = []
        for w in range(cohort_weeks):
            window_start = week_start + timedelta(weeks=w)
            window_end = window_start + timedelta(weeks=1)
            if window_start > now:
                break
            returned = ActivityEvent.objects.filter(
                user_id__in=cohort_users,
                created_at__gte=window_start, created_at__lt=window_end,
            ).values('user_id').distinct().count()
            points.append(round(returned / cohort_size * 100, 1))
        result.append({'cohort': week_start.strftime('%d/%m'), 'size': cohort_size, 'retention_pct': points})
    return result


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

        timeline_list = []
        for i in range(period):
            day = (since + timedelta(days=i)).date()
            row = daily_map.get(day)
            timeline_list.append({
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
            'timeline': timeline_list,
            'top_products': top_products,
            'status_distribution': status_distribution,
        })


class RealtimeDashboardAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        now = timezone.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        events_today = ActivityEvent.objects.filter(created_at__gte=today_start)

        return Response({
            'active_now': count_active_now(),
            'events_today_total': events_today.count(),
            'events_today_by_type': list(events_today.values('event_type').annotate(count=Count('id')).order_by('-count')),
            'hourly_activity': _hourly_activity(24),
            'retention_curve': _retention_curve(6),
            'generated_at': now.isoformat(),
        })


@staff_member_required
def realtime_dashboard_page(request):
    return render(request, 'analytics/realtime_dashboard.html')


@staff_member_required
def dashboard_hub_page(request):
    from apps.analytics.middleware import count_active_now
    from apps.analytics.models import ActivityEvent
    from apps.orders.models import Order
    from django.db.models import Sum

    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    since_30d = now - timedelta(days=30)

    revenue_30d = Order.objects.exclude(status__in=ACTIVE_STATUSES_EXCLUDE).filter(
        created_at__gte=since_30d
    ).aggregate(s=Sum('total'))['s'] or 0

    context = {
        'active_now': count_active_now(),
        'events_today': ActivityEvent.objects.filter(created_at__gte=today_start).count(),
        'revenue_30d': revenue_30d,
        'orders_30d': Order.objects.exclude(status__in=ACTIVE_STATUSES_EXCLUDE).filter(created_at__gte=since_30d).count(),
    }
    return render(request, 'analytics/dashboard_hub.html', context)


@staff_member_required
def revenue_dashboard_page(request):
    return render(request, 'analytics/revenue_dashboard.html')