from django.contrib import admin
from .models import MarketSource, PriceRecord, PriceTrend, PriceAlert


@admin.register(MarketSource)
class MarketSourceAdmin(admin.ModelAdmin):
    list_display  = ['name', 'city', 'source_type', 'is_active', 'last_scraped']
    list_filter   = ['source_type', 'is_active', 'city']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(PriceRecord)
class PriceRecordAdmin(admin.ModelAdmin):
    list_display  = ['product', 'market', 'price', 'unit', 'recorded_by', 'is_verified', 'recorded_at']
    list_filter   = ['recorded_by', 'is_verified', 'market__city']
    list_editable = ['is_verified']
    search_fields = ['product__name', 'market__name']
    date_hierarchy = 'recorded_at'


@admin.register(PriceTrend)
class PriceTrendAdmin(admin.ModelAdmin):
    list_display = ['product', 'market', 'period', 'period_date', 'avg_price', 'min_price', 'max_price']
    list_filter  = ['period', 'market']


@admin.register(PriceAlert)
class PriceAlertAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'alert_type', 'notify_via', 'is_active', 'last_triggered']
    list_filter  = ['alert_type', 'notify_via', 'is_active']
