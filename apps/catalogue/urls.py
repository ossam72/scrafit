from django.urls import path
from . import views

app_name = 'catalogue'

urlpatterns = [
    path('', views.home, name='home'),
    path('produits/', views.product_list, name='product_list'),
    path('boutiques/<slug:slug>/', views.brand_detail, name='brand_detail'),
    path('produits/<slug:slug>/', views.product_detail, name='product_detail'),
    path('recherche/', views.search, name='search'),
    path('panier/', views.cart_detail, name='cart'),
    path('panier/ajouter/<uuid:product_id>/', views.cart_add, name='cart_add'),
    path('panier/retirer/<int:item_id>/', views.cart_remove, name='cart_remove'),
    path('vendeur/', views.seller_dashboard, name='seller_dashboard'),
    path('vendeur/nouveau-produit/', views.product_create, name='product_create'),
    path('produits/<uuid:product_id>/photo/', views.upload_product_image, name='upload_image'),
    path('ventes-flash/', views.ventes_flash, name='ventes_flash'),
    path('set-location/', views.set_location, name='set_location'),
    path('set-geolocation/', views.set_geolocation, name='set_geolocation'),
    path('panier/modifier/<int:item_id>/', views.cart_update, name='cart_update'),
    path('groupements/', views.group_buy_list, name='group_buy_list'),
    path('groupements/<int:group_id>/', views.group_buy_detail, name='group_buy_detail'),
    path('groupements/<int:group_id>/rejoindre/', views.group_buy_join, name='group_buy_join'),
    path('groupements/<int:group_id>/quitter/', views.group_buy_leave, name='group_buy_leave'),
    path('groupements/<int:group_id>/finaliser/', views.group_buy_checkout, name='group_buy_checkout'),
    path('wishlist/', views.wishlist_page, name='wishlist'),
    path('wishlist/toggle/<uuid:product_id>/', views.wishlist_toggle, name='wishlist_toggle'),
  path('notre-histoire/', views.our_story, name='our_story'),
path('produits/<uuid:product_id>/avis/', views.submit_review, name='submit_review'),
path('produits/<uuid:product_id>/revendre/', views.reseller_share, name='reseller_share'),
path('r/<str:code>/', views.reseller_redirect, name='reseller_redirect'),
path('mes-reventes/', views.my_resales, name='my_resales'),
path('produits/<uuid:product_id>/revendre/commander/', views.reseller_checkout, name='reseller_checkout'),
]