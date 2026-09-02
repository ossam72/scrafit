from django.urls import path
from .views import (
    AnalyticsDashboardAPIView, RealtimeDashboardAPIView, realtime_dashboard_page,
    dashboard_hub_page, revenue_dashboard_page,
)

urlpatterns = [
    path('', dashboard_hub_page, name='dashboard_hub'),
    path('dashboard/', AnalyticsDashboardAPIView.as_view(), name='analytics-dashboard'),
    path('revenus/', revenue_dashboard_page, name='revenue_dashboard_page'),
    path('realtime/', RealtimeDashboardAPIView.as_view(), name='analytics-realtime'),
    path('temps-reel/', realtime_dashboard_page, name='realtime_dashboard_page'),
]