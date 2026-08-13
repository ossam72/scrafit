from django.contrib.auth import get_user_model
from django.db.models import Count, Sum, Max, Q, Prefetch
from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Tag, CustomerTag, CustomerNote
from .serializers import (
    TagSerializer, CustomerNoteSerializer,
    CustomerListSerializer, CustomerDetailSerializer,
)

User = get_user_model()

ORDER_RELATED_NAME = 'orders'
ORDER_AMOUNT_FIELD = 'total'


def _annotated_customers_qs():
    return User.objects.filter(role=User.Role.BUYER).annotate(
        orders_count=Count(ORDER_RELATED_NAME, distinct=True),
        total_spent=Sum(f'{ORDER_RELATED_NAME}__{ORDER_AMOUNT_FIELD}'),
        last_order_date=Max(f'{ORDER_RELATED_NAME}__created_at'),
    ).prefetch_related(
        Prefetch('crm_tags__tag', queryset=Tag.objects.all())
    )


class CustomerListAPIView(APIView):
    """
    GET /api/v1/crm/customers/?search=xxx&tag=<slug>&min_score=50&page=1
    Pagination simple par page de 25 pour rester léger même avec beaucoup de clients.
    """
    permission_classes = [permissions.IsAuthenticated]
    PAGE_SIZE = 25

    def get(self, request):
        qs = _annotated_customers_qs()

        search = request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(username__icontains=search) | Q(first_name__icontains=search) |
                Q(last_name__icontains=search) | Q(phone__icontains=search)
            )

        tag_slug = request.query_params.get('tag')
        if tag_slug:
            qs = qs.filter(crm_tags__tag__slug=tag_slug)

        page = int(request.query_params.get('page', 1))
        start = (page - 1) * self.PAGE_SIZE
        end = start + self.PAGE_SIZE
        total = qs.count()

        serializer = CustomerListSerializer(qs[start:end], many=True)
        data = serializer.data

        min_score = request.query_params.get('min_score')
        if min_score:
            data = [c for c in data if c['score'] >= int(min_score)]

        return Response({
            'results': data,
            'count': total,
            'page': page,
            'total_pages': (total // self.PAGE_SIZE) + (1 if total % self.PAGE_SIZE else 0),
        })


class CustomerDetailAPIView(APIView):
    """GET /api/v1/crm/customers/<id>/ — fiche complète."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, customer_id):
        try:
            customer = _annotated_customers_qs().get(pk=customer_id)
        except User.DoesNotExist:
            return Response({'detail': 'Client introuvable.'}, status=404)

        return Response(CustomerDetailSerializer(customer).data)


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [permissions.IsAuthenticated]


class CustomerNoteViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerNoteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = CustomerNote.objects.select_related('author').all()
        customer_id = self.request.query_params.get('customer')
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class CustomerTagAssignAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, customer_id):
        tag_id = request.data.get('tag_id')
        customer = User.objects.get(pk=customer_id)
        tag = Tag.objects.get(pk=tag_id)
        obj, created = CustomerTag.objects.get_or_create(
            customer=customer, tag=tag, defaults={'assigned_by': request.user}
        )
        return Response(TagSerializer(tag).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def delete(self, request, customer_id, tag_id):
        CustomerTag.objects.filter(customer_id=customer_id, tag_id=tag_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomerRecommendationsAPIView(APIView):
    """GET /api/v1/crm/customers/<id>/recommendations/"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, customer_id):
        from apps.catalogue.recommendations import top_products_for_customer
        from apps.catalogue.serializers import ProductSerializer

        products = top_products_for_customer(customer_id)
        return Response(ProductSerializer(products, many=True).data)