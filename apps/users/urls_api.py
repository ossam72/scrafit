from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import api_views

urlpatterns = [
    path('token/', TokenObtainPairView.as_view(), name='token_obtain'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('register/', api_views.RegisterView.as_view(), name='register'),
    path('me/', api_views.MeView.as_view(), name='me'),
    path('location/update/', api_views.LocationUpdateView.as_view(), name='location_update'),
]
