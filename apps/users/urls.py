from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'users'

urlpatterns = [
    path('inscription/', views.register, name='register'),
    path('connexion/', auth_views.LoginView.as_view(template_name='users/login.html'), name='login'),
    path('deconnexion/', auth_views.LogoutView.as_view(), name='logout'),
    path('profil/', views.profile, name='profile'),
    path('profil/modifier/', views.profile_edit, name='profile_edit'),
    path('adresses/', views.addresses, name='addresses'),
    path('commandes/', views.my_orders, name='my_orders'),
    path('alertes-prix/', views.my_price_alerts, name='my_price_alerts'),
]
