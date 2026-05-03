"""Serializers ScrafitPay API."""

from decimal import Decimal

from rest_framework import serializers


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=0, min_value=Decimal('1'))
    method = serializers.ChoiceField(
        choices=[
            ('orange_money', 'Orange Money'),
            ('moov_money', 'Moov Money'),
            ('wave', 'Wave'),
            ('fedapay', 'FedaPay (placeholder)'),
        ],
        default='orange_money',
    )
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)


class WithdrawSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=0, min_value=Decimal('1'))
    phone = serializers.CharField(max_length=20)


class EscrowCreateSerializer(serializers.Serializer):
    seller_id = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=14, decimal_places=0, min_value=Decimal('1'))
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)


class EscrowReleaseSerializer(serializers.Serializer):
    release_code = serializers.CharField(min_length=6, max_length=6)
    escrow_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_release_code(self, value):
        if not value.isdigit():
            raise serializers.ValidationError('Le code doit contenir 6 chiffres.')
        return value


class EscrowRefundSerializer(serializers.Serializer):
    escrow_id = serializers.UUIDField()


class ReleaseQrSerializer(serializers.Serializer):
    """Corps pour génération PNG du code de libération."""

    release_code = serializers.CharField(min_length=6, max_length=6)

    def validate_release_code(self, value):
        if not value.isdigit():
            raise serializers.ValidationError('Le code doit contenir 6 chiffres.')
        return value
