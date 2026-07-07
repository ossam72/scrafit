from django.urls import path
from . import views

app_name = 'users'

urlpatterns = [
    path('connexion/',      views.login_view,         name='login'),
    path('deconnexion/',    views.logout_view,         name='logout'),
    path('inscription/',    views.register_view,       name='register'),
    path('profil/',         views.profile_view,        name='profile'),
    path('alertes-prix/',   views.my_price_alerts,     name='my_price_alerts'),
    path('alertes-prix/<int:alert_id>/supprimer/', views.delete_price_alert, name='delete_alert'),
]