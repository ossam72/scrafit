from django.urls import path
from . import views
app_name = 'prices'
urlpatterns = [
    path('', views.price_dashboard, name='dashboard'),
    path('produit/<slug:slug>/', views.product_prices, name='product_prices'),
    path('signaler/', views.report_price, name='report_price'),
    path('alertes/creer/<uuid:product_id>/', views.create_alert, name='create_alert'),
]
