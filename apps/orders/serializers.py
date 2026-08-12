from rest_framework import serializers
from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            'id', 'product_name', 'product_sku',
            'unit_price', 'quantity', 'subtotal',
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True
    )
    user_email = serializers.CharField(
        source='user.email', read_only=True
    )

    class Meta:
        model = Order
        fields = [
            'id', 'reference', 'status', 'status_display',
            'user_email',
            'delivery_name', 'delivery_phone',
            'delivery_city', 'delivery_street',
            'subtotal', 'delivery_fee', 'total',
            'notes', 'created_at', 'updated_at',
            'payment_method', 'paid_at',
            'delivered_at', 'items',
        ]


class OrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)