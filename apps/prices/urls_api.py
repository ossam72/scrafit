from django.urls import path
from . import api_views
urlpatterns = [
    path('records/', api_views.PriceRecordListCreate.as_view(), name='price_records'),
    path('trends/', api_views.PriceTrendList.as_view(), name='price_trends'),
    path('report/', api_views.ReportPriceView.as_view(), name='report_price'),
]
