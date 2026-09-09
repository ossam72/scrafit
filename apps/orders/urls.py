from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.order_list, name='list'),
    path('checkout/', views.checkout, name='checkout'),
    path('<uuid:order_id>/', views.order_detail, name='detail'),
    path('<uuid:order_id>/annuler/', views.order_cancel, name='cancel'),
    path('reserver/<uuid:product_id>/', views.reserve_service, name='reserve_service'),
]