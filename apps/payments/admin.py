from django.contrib import admin
from .models import Payment, Refund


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
