from rest_framework import viewsets, filters, status as http_status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticatedOrReadOnly, SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import Product, Category, ProductImage, Attribute, AttributeValue, ProductVariant
from .serializers import (
    ProductSerializer, ProductWriteSerializer, CategorySerializer, ProductImageSerializer,
    AttributeSerializer, ProductVariantSerializer, ProductVariantWriteSerializer,
)


class IsSellerOwnerOrReadOnly(BasePermission):
    """Lecture libre. Écriture réservée au vendeur propriétaire du produit."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.seller_id == request.user.id


class ProductViewSet(viewsets.ModelViewSet):
    """
    Lecture publique (catalogue actif) par défaut.
    Avec ?mine=true et authentification : produits du vendeur connecté,
    tous statuts confondus (pour la gestion depuis le dashboard).
    """

    permission_classes = [IsAuthenticatedOrReadOnly, IsSellerOwnerOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'status', 'pilier']
    search_fields = ['name', 'description']
    ordering_fields = ['price', 'created_at', 'views_count', 'stock']
    ordering = ['-created_at']

    def get_queryset(self):
        qs = (
            Product.objects
            .select_related('category', 'seller')
            .prefetch_related('images', 'variants__attribute_values__attribute', 'variants__images')
        )

        mine = self.request.query_params.get('mine')
        if mine and self.request.user.is_authenticated:
            return qs.filter(seller=self.request.user)

        return qs.filter(status=Product.Status.ACTIVE)

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return ProductWriteSerializer
        return ProductSerializer

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        full = ProductSerializer(serializer.instance)
        return Response(full.data, status=http_status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        full = ProductSerializer(serializer.instance)
        return Response(full.data)

    @action(detail=True, methods=['patch'], url_path='stock')
    def update_stock(self, request, pk=None):
        """PATCH /products/<id>/stock/  body: {"stock": 12}  — pour produits SANS variantes."""
        product = self.get_object()

        if product.has_variants:
            return Response(
                {'error': 'Ce produit a des variantes — modifiez le stock de chaque variante individuellement.'},
                status=http_status.HTTP_400_BAD_REQUEST,
            )

        try:
            new_stock = int(request.data.get('stock'))
        except (TypeError, ValueError):
            return Response({'error': 'Stock invalide.'}, status=http_status.HTTP_400_BAD_REQUEST)

        if new_stock < 0:
            return Response({'error': 'Le stock ne peut pas être négatif.'}, status=http_status.HTTP_400_BAD_REQUEST)

        product.stock = new_stock
        product.save(update_fields=['stock', 'updated_at'])

        return Response(ProductSerializer(product).data)

    @action(detail=True, methods=['post'], url_path='images', parser_classes=[MultiPartParser, FormParser])
    def upload_image(self, request, pk=None):
        """POST /products/<id>/images/  multipart: image, is_main (optionnel), variant (optionnel)"""
        product = self.get_object()
        image_file = request.FILES.get('image')

        if not image_file:
            return Response({'error': 'Fichier image obligatoire.'}, status=http_status.HTTP_400_BAD_REQUEST)

        is_main = request.data.get('is_main') in ('true', 'True', '1', True)
        variant_id = request.data.get('variant')

        variant = None
        if variant_id:
            try:
                variant = product.variants.get(id=variant_id)
            except ProductVariant.DoesNotExist:
                return Response({'error': 'Variante introuvable.'}, status=http_status.HTTP_404_NOT_FOUND)

        img = ProductImage.objects.create(
            product=product,
            variant=variant,
            image=image_file,
            is_main=is_main or not product.images.exists(),
        )

        return Response(ProductImageSerializer(img).data, status=http_status.HTTP_201_CREATED)

    @action(detail=True, methods=['delete'], url_path='images/(?P<image_id>[^/.]+)')
    def delete_image(self, request, pk=None, image_id=None):
        product = self.get_object()
        ProductImage.objects.filter(product=product, id=image_id).delete()
        return Response(status=http_status.HTTP_204_NO_CONTENT)

    # =====================================================
    # VARIANTES
    # =====================================================

    @action(detail=True, methods=['get', 'post'], url_path='variants')
    def variants(self, request, pk=None):
        """
        GET  /products/<id>/variants/  — liste les variantes du produit
        POST /products/<id>/variants/  — crée une nouvelle variante
             body: {"attribute_value_ids": [1, 3], "stock": 10, "price_override": null}
        """
        product = self.get_object()

        if request.method == 'GET':
            return Response(ProductVariantSerializer(product.variants.all(), many=True).data)

        # POST — seul le vendeur propriétaire peut créer une variante
        if product.seller_id != request.user.id:
            return Response({'error': 'Non autorisé.'}, status=http_status.HTTP_403_FORBIDDEN)

        serializer = ProductVariantWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        variant = serializer.save(product=product)

        return Response(ProductVariantSerializer(variant).data, status=http_status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch', 'delete'], url_path='variants/(?P<variant_id>[^/.]+)')
    def variant_detail(self, request, pk=None, variant_id=None):
        """
        PATCH  /products/<id>/variants/<variant_id>/  — modifie stock/prix/attributs
        DELETE /products/<id>/variants/<variant_id>/  — supprime la variante
        """
        product = self.get_object()

        if product.seller_id != request.user.id:
            return Response({'error': 'Non autorisé.'}, status=http_status.HTTP_403_FORBIDDEN)

        try:
            variant = product.variants.get(id=variant_id)
        except ProductVariant.DoesNotExist:
            return Response({'error': 'Variante introuvable.'}, status=http_status.HTTP_404_NOT_FOUND)

        if request.method == 'DELETE':
            variant.delete()
            return Response(status=http_status.HTTP_204_NO_CONTENT)

        serializer = ProductVariantWriteSerializer(variant, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(ProductVariantSerializer(variant).data)
    
    @action(detail=True, methods=['get'], url_path='recommendations')
    def recommendations(self, request, pk=None):
        """GET /products/<id>/recommendations/ — produits achetés ensemble."""
        from .recommendations import frequently_bought_together
        recs = frequently_bought_together(pk)
        return Response(recs)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer


class AttributeViewSet(viewsets.ModelViewSet):
    """
    Gestion des attributs partagés (Couleur, Taille...). Lecture libre,
    écriture réservée aux utilisateurs authentifiés (vendeurs).
    """
    queryset = Attribute.objects.prefetch_related('values')
    serializer_class = AttributeSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    @action(detail=True, methods=['post'], url_path='values')
    def add_value(self, request, pk=None):
        """POST /attributes/<id>/values/  body: {"value": "Rouge", "hex_color": "#FF0000"}"""
        attribute = self.get_object()

        value = request.data.get('value', '').strip()
        if not value:
            return Response({'error': 'value obligatoire.'}, status=http_status.HTTP_400_BAD_REQUEST)

        av, created = AttributeValue.objects.get_or_create(
            attribute=attribute, value=value,
            defaults={'hex_color': request.data.get('hex_color', '')},
        )

        from .serializers import AttributeValueSerializer
        return Response(
            AttributeValueSerializer(av).data,
            status=http_status.HTTP_201_CREATED if created else http_status.HTTP_200_OK,
        )