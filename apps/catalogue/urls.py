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
    path('panier/modifier/<int:item_id>/', views.cart_update, name='cart_update'),
    path('groupements/', views.group_buy_list, name='group_buy_list'),
path('groupements/<int:group_id>/', views.group_buy_detail, name='group_buy_detail'),
path('groupements/<int:group_id>/rejoindre/', views.group_buy_join, name='group_buy_join'),
path('groupements/<int:group_id>/quitter/', views.group_buy_leave, name='group_buy_leave'),
path('wishlist/', views.wishlist_page, name='wishlist'),
path('wishlist/toggle/<uuid:product_id>/', views.wishlist_toggle, name='wishlist_toggle'),
]