from rest_framework import serializers
from .models import Product, Category, ProductImage


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'image']


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'alt_text', 'is_main']


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    images   = ProductImageSerializer(many=True, read_only=True)
    avg_rating      = serializers.ReadOnlyField()
    discount_percent = serializers.ReadOnlyField()
    is_on_sale      = serializers.ReadOnlyField()

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'slug', 'description', 'price', 'compare_price',
            'discount_percent', 'is_on_sale', 'stock', 'unit', 'sku',
            'category', 'images', 'avg_rating', 'is_featured', 'created_at',
        ]
