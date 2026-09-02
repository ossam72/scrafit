from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('portefeuille/', views.wallet_deposit, name='wallet_deposit'),
    path('webhook/stripe/', views.stripe_webhook, name='stripe_webhook'),
    path('webhook/cinetpay/', views.cinetpay_webhook, name='cinetpay_webhook'),
    path('webhook/cinetpay-depot/', views.cinetpay_deposit_webhook, name='cinetpay_deposit_webhook'),
    path('<uuid:order_id>/', views.payment_page, name='payment'),
    path('<uuid:order_id>/success/', views.payment_success, name='success'),
    path('<uuid:order_id>/failed/', views.payment_failed, name='failed'),
    path('<uuid:order_id>/confirmer-livraison/', views.confirm_delivery, name='confirm_delivery'),
    path('<uuid:order_id>/signaler-probleme/', views.report_delivery_issue, name='report_issue'),
]