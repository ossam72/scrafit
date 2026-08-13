from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import CustomerRecommendationsAPIView  # ajoute cet import

from .views import (
    CustomerListAPIView, CustomerDetailAPIView, TagViewSet,
    CustomerNoteViewSet, CustomerTagAssignAPIView
)

router = DefaultRouter()
router.register(r'tags', TagViewSet, basename='crm-tags')
router.register(r'notes', CustomerNoteViewSet, basename='crm-notes')

urlpatterns = [
    path('customers/', CustomerListAPIView.as_view(), name='crm-customers'),
    path('customers/<int:customer_id>/', CustomerDetailAPIView.as_view(), name='crm-customer-detail'),
    path('customers/<int:customer_id>/tags/', CustomerTagAssignAPIView.as_view(), name='crm-customer-tag-add'),
    path('customers/<int:customer_id>/tags/<int:tag_id>/', CustomerTagAssignAPIView.as_view(), name='crm-customer-tag-remove'),
    path('customers/<int:customer_id>/recommendations/', CustomerRecommendationsAPIView.as_view(), name='crm-customer-recommendations'),
] + router.urls