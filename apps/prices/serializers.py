from rest_framework import serializers
from .models import PriceRecord, PriceTrend, MarketSource, PriceAlert


class MarketSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = MarketSource
        fields = ['id', 'name', 'city', 'source_type', 'latitude', 'longitude']


class PriceRecordSerializer(serializers.ModelSerializer):
    market_name  = serializers.CharField(source='market.name', read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = PriceRecord
        fields = ['id', 'product', 'product_name', 'market', 'market_name',
                  'price', 'unit', 'recorded_at', 'recorded_by', 'is_verified']
        read_only_fields = ['recorded_at', 'is_verified']


class PriceTrendSerializer(serializers.ModelSerializer):
    market = MarketSourceSerializer(read_only=True)

    class Meta:
        model = PriceTrend
        fields = ['id', 'product', 'market', 'period', 'period_date',
                  'avg_price', 'min_price', 'max_price', 'record_count']
