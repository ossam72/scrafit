from django.contrib import admin
from .models import Order, OrderItem, Shipment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['subtotal']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'user', 'status', 'total', 'created_at']
    list_filter   = ['status']
    search_fields = ['reference', 'user__username', 'user__email']
    readonly_fields = ['reference', 'created_at', 'updated_at']
    inlines       = [OrderItemInline]


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ['order', 'method', 'tracking', 'shipped_at']
