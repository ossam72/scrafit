from django.contrib import admin
from .models import Payment, Refund
from .wallet_models import Escrow, Wallet, WalletTransaction


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ['user', 'balance', 'currency', 'updated_at']
    search_fields = ['user__username', 'user__email']
    readonly_fields = ['updated_at']


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ['id', 'kind', 'amount', 'status', 'sender', 'receiver', 'reference', 'created_at']
    list_filter = ['kind', 'status']
    search_fields = ['reference', 'id']
    readonly_fields = ['id', 'created_at']


@admin.register(Escrow)
class EscrowAdmin(admin.ModelAdmin):
    list_display = ['id', 'buyer', 'seller', 'amount', 'status', 'is_delivered', 'created_at']
    list_filter = ['status']
    search_fields = ['id', 'buyer__username', 'seller__username']
    readonly_fields = ['id', 'release_code_hash', 'created_at', 'updated_at']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display  = ['order', 'method', 'amount', 'status', 'phone_number', 'initiated_at']
    list_filter   = ['method', 'status']
    search_fields = ['order__reference', 'phone_number', 'provider_ref']
    readonly_fields = ['initiated_at', 'completed_at', 'provider_data']


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ['payment', 'amount', 'status', 'requested_at']
    list_editable = ['status']
