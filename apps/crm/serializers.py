from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Tag, CustomerTag, CustomerNote

User = get_user_model()


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['id', 'name', 'slug', 'color', 'created_at']
        read_only_fields = ['slug', 'created_at']


class CustomerNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = CustomerNote
        fields = ['id', 'customer', 'author', 'author_name', 'content', 'created_at']
        read_only_fields = ['author', 'created_at']

    def get_author_name(self, obj):
        if not obj.author:
            return None
        return obj.author.get_full_name() or obj.author.username


class CustomerListSerializer(serializers.ModelSerializer):
    tags = serializers.SerializerMethodField()
    score = serializers.SerializerMethodField()
    orders_count = serializers.IntegerField(read_only=True, default=0)
    total_spent = serializers.FloatField(read_only=True, default=0)
    last_order_date = serializers.DateTimeField(read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name', 'phone', 'city',
            'is_verified', 'date_joined', 'orders_count', 'total_spent',
            'last_order_date', 'tags', 'score',
        ]

    def get_tags(self, obj):
        # obj.prefetched_tags est injecté par la vue via Prefetch() pour éviter le N+1
        tags = getattr(obj, 'prefetched_tags', None)
        if tags is None:
            tags = Tag.objects.filter(customers__customer=obj)
        return TagSerializer(tags, many=True).data

    def get_score(self, obj):
        orders_count = getattr(obj, 'orders_count', 0) or 0
        total_spent = getattr(obj, 'total_spent', 0) or 0
        score = min(40, orders_count * 8) + min(40, total_spent / 5000) + (20 if obj.is_verified else 0)
        return round(min(100, score))


class CustomerDetailSerializer(CustomerListSerializer):
    """Fiche client complète : stats + tags + notes."""
    notes = serializers.SerializerMethodField()
    addresses = serializers.SerializerMethodField()

    class Meta(CustomerListSerializer.Meta):
        fields = CustomerListSerializer.Meta.fields + [
            'notes', 'addresses', 'orange_money_number', 'moov_money_number', 'wave_number',
        ]

    def get_notes(self, obj):
        notes = CustomerNote.objects.filter(customer=obj).select_related('author')
        return CustomerNoteSerializer(notes, many=True).data

    def get_addresses(self, obj):
        # ⚠️ suppose que le related_name par défaut 'addresses' existe sur Address (confirmé dans ton modèle User)
        return [
            {
                'id': a.id, 'label': a.label, 'recipient': a.recipient,
                'street': a.street, 'city': a.city, 'is_default': a.is_default,
            }
            for a in obj.addresses.all()
        ]