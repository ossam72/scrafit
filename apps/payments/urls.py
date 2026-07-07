from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('<uuid:order_id>/',         views.payment_page,    name='payment'),
    path('<uuid:order_id>/success/', views.payment_success, name='success'),
    path('<uuid:order_id>/failed/',  views.payment_failed,  name='failed'),
    path('webhook/stripe/',          views.stripe_webhook,  name='stripe_webhook'),
]