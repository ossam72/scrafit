from django.urls import path
from . import views
app_name = 'payments'
urlpatterns = [
    path('initier/<uuid:order_id>/', views.initiate, name='initiate'),
    path('callback/', views.callback, name='callback'),
    path('succes/<uuid:order_id>/', views.success, name='success'),
]
