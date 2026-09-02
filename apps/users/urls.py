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
    path('polyraaga-dot/', views.polyraaga_dot, name='polyraaga_dot'),
    path('recompenses/', views.rewards, name='rewards'),
    path('carte-cadeau/', views.gift_card, name='gift_card'),
    path('preferences-notification/', views.notification_preferences, name='notification_preferences'),
    path('telecharger-application/', views.download_app, name='download_app'),
        path('alertes/', views.alerts_list, name='alerts_list'),
    path('alertes/lues/', views.alerts_mark_read, name='alerts_mark_read'),
    path('alertes/dropdown/', views.alerts_dropdown, name='alerts_dropdown'),
    path('alertes/preferences/', views.alert_preferences, name='alert_preferences'),
]