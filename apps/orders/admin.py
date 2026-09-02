from django.contrib import admin
from .models import Order, OrderItem, Shipment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['subtotal']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'user', 'status', 'total', 'is_reseller_order', 'margin_amount', 'margin_paid', 'created_at']
    list_filter   = ['status', 'is_reseller_order', 'margin_paid']
    search_fields = ['reference', 'user__username', 'user__email']
    readonly_fields = ['reference', 'created_at', 'updated_at']
    inlines       = [OrderItemInline]
    actions       = ['mark_delivered_and_pay_reseller']

    def save_model(self, request, obj, form, change):
        was_delivered = False
        if change and obj.pk:
            was_delivered = Order.objects.filter(pk=obj.pk, status='delivered').exists()
        super().save_model(request, obj, form, change)
        if obj.status == 'delivered' and not was_delivered and obj.is_reseller_order:
            from apps.payments.views import pay_out_reseller_margin
            pay_out_reseller_margin(obj)

    @admin.action(description="Marquer comme livrée (et verser la marge du revendeur)")
    def mark_delivered_and_pay_reseller(self, request, queryset):
        from apps.payments.views import pay_out_reseller_margin
        count = 0
        for order in queryset:
            order.status = 'delivered'
            order.save(update_fields=['status'])
            if order.is_reseller_order:
                pay_out_reseller_margin(order)
            count += 1
        self.message_user(request, f"{count} commande(s) marquée(s) livrée(s).")


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ['order', 'method', 'tracking', 'shipped_at']