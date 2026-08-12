from rest_framework import serializers
from .models import Product, Category, ProductImage, Attribute, AttributeValue, ProductVariant


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'image']


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'alt_text', 'is_main', 'order', 'variant']


class AttributeValueSerializer(serializers.ModelSerializer):
    attribute_name = serializers.CharField(source='attribute.name', read_only=True)

    class Meta:
        model = AttributeValue
        fields = ['id', 'attribute', 'attribute_name', 'value', 'hex_color']


class AttributeSerializer(serializers.ModelSerializer):
    values = AttributeValueSerializer(many=True, read_only=True)

    class Meta:
        model = Attribute
        fields = ['id', 'name', 'slug', 'values']


class ProductVariantSerializer(serializers.ModelSerializer):
    attribute_values = AttributeValueSerializer(many=True, read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    display_attributes = serializers.ReadOnlyField()
    price = serializers.ReadOnlyField()
    is_low_stock = serializers.ReadOnlyField()
    is_out_of_stock = serializers.ReadOnlyField()

    class Meta:
        model = ProductVariant
        fields = [
            'id', 'sku', 'price_override', 'price', 'stock', 'is_active',
            'attribute_values', 'images', 'display_attributes',
            'is_low_stock', 'is_out_of_stock', 'created_at',
        ]


class ProductVariantWriteSerializer(serializers.ModelSerializer):
    """Écriture — création/modification d'une variante. attribute_value_ids en entrée."""
    attribute_value_ids = serializers.PrimaryKeyRelatedField(
        source='attribute_values', queryset=AttributeValue.objects.all(),
        many=True, required=False,
    )

    class Meta:
        model = ProductVariant
        fields = ['price_override', 'stock', 'is_active', 'attribute_value_ids']

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Le stock ne peut pas être négatif.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    """Lecture — format complet, utilisé par la vitrine et le picker WhatsApp."""
    category = CategorySerializer(read_only=True)
    images   = ProductImageSerializer(many=True, read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    avg_rating      = serializers.ReadOnlyField()
    discount_percent = serializers.ReadOnlyField()
    is_on_sale      = serializers.ReadOnlyField()
    has_variants    = serializers.ReadOnlyField()
    total_stock     = serializers.ReadOnlyField()
    status_display  = serializers.CharField(source='get_status_display', read_only=True)
    pilier_display  = serializers.CharField(source='get_pilier_display', read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'slug', 'description', 'price', 'compare_price',
            'discount_percent', 'is_on_sale', 'stock', 'unit', 'sku',
            'category', 'images', 'avg_rating', 'is_featured', 'created_at',
            'status', 'status_display', 'pilier', 'pilier_display', 'views_count',
            'variants', 'has_variants', 'total_stock',
        ]


class ProductWriteSerializer(serializers.ModelSerializer):
    """Écriture — création/modification. Le vendeur est fixé côté vue, jamais par le client."""

    class Meta:
        model = Product
        fields = [
            'name', 'description', 'price', 'compare_price', 'stock',
            'unit', 'category', 'pilier', 'status', 'is_featured',
        ]

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Le prix ne peut pas être négatif.")
        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Le stock ne peut pas être négatif.")
        return value