from django.contrib import admin
from django.utils.html import format_html
from .models import (
    Category, Product, ProductImage, Review,
    Cart, CartItem, GroupBuy, GroupBuyParticipant,
    WishlistItem, GroupDemand, EssentialCategory, 
    Brand, ResellerLink, Banner, ServiceZone
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    fields = ['image', 'alt_text', 'is_main', 'order']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['thumb', 'name', 'parent', 'order', 'is_featured', 'is_active']
    list_editable = ['order', 'is_featured', 'is_active']
    list_filter = ['is_active', 'is_featured', 'parent']
    search_fields = ['name']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['thumb_large']
    fields = ['name', 'slug', 'parent', 'description', 'icon',
              'image', 'thumb_large', 'banner',
              'is_featured', 'order', 'is_active']

    def thumb(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:36px;height:36px;border-radius:50%;object-fit:cover;">',
                obj.image.url
            )
        return obj.icon
    thumb.short_description = 'Aperçu'

    def thumb_large(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="max-width:200px;border-radius:12px;">', obj.image.url)
        return "—"
    thumb_large.short_description = 'Aperçu image'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'pilier', 'category', 'price', 'stock', 'status', 'is_featured']
    list_filter = ['pilier', 'status', 'is_featured', 'category']
    search_fields = ['name', 'sku', 'description']
    list_editable = ['status', 'is_featured', 'stock']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['views_count', 'created_at', 'updated_at']


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['product', 'is_main', 'order']
    list_filter = ['is_main']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display  = ['product', 'user', 'rating', 'verified_purchase', 'is_approved', 'created_at']
    list_filter   = ['is_approved', 'verified_purchase', 'rating']
    list_editable = ['is_approved']
    search_fields = ['product__name', 'user__email']
    actions       = ['approve_reviews']

    @admin.action(description="Approuver les avis sélectionnés")
    def approve_reviews(self, request, queryset):
        count = queryset.update(is_approved=True)
        self.message_user(request, f"{count} avis approuvé(s).")

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['user', 'session_id', 'created_at']


@admin.register(GroupBuy)
class GroupBuyAdmin(admin.ModelAdmin):
    list_display = ['product', 'city', 'current_qty', 'target_qty', 'status', 'deadline']
    list_filter = ['status', 'city']
    search_fields = ['product__name']


@admin.register(GroupDemand)
class GroupDemandAdmin(admin.ModelAdmin):
    list_display = ['product', 'city', 'current_count', 'threshold', 'status', 'discount_pct']
    list_filter = ['status', 'city']
    search_fields = ['product__name']


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'city', 'created_at']
    list_filter = ['city']


@admin.register(EssentialCategory)
class EssentialCategoryAdmin(admin.ModelAdmin):
    list_display = ['thumb', 'name', 'promo_label', 'order', 'is_active']
    readonly_fields = ['thumb']

    def thumb(self, obj):
        if obj.image:
            from django.utils.html import format_html
            return format_html('<img src="{}" style="width:40px;height:40px;border-radius:50%;object-fit:cover;">', obj.image.url)
        return obj.icon
    thumb.short_description = 'Aperçu'
    list_editable = ['order', 'is_active']
    list_filter = ['is_active']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_official', 'is_featured', 'order']
    list_editable = ['is_featured', 'order']
    list_filter = ['is_official', 'is_featured']
    prepopulated_fields = {'slug': ('name',)}
    filter_horizontal = ['products']
    search_fields = ['name']
    readonly_fields = ['products_count']

    def products_count(self, obj):
        return obj.products.filter(status='active').count()
    products_count.short_description = 'Produits actifs'


@admin.register(ResellerLink)
class ResellerLinkAdmin(admin.ModelAdmin):
    list_display = ['reseller', 'product', 'code', 'clicks', 'orders_count', 'created_at']
    list_filter = ['created_at']
    search_fields = ['reseller__username', 'product__name', 'code']
    readonly_fields = ['code', 'clicks', 'orders_count', 'created_at']


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ['thumb', 'title', 'placement', 'kind', 'is_active', 'order', 'starts_at', 'ends_at']
    list_editable = ['order', 'is_active']
    list_filter = ['placement', 'kind', 'is_active']
    search_fields = ['title', 'subtitle']

    def thumb(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width:60px;height:36px;object-fit:cover;border-radius:6px;">', obj.image.url)
        return "—"
    thumb.short_description = 'Aperçu'


@admin.register(ServiceZone)
class ServiceZoneAdmin(admin.ModelAdmin):
    list_display = ['name', 'city', 'status', 'is_active', 'delivery_fee', 'free_delivery_threshold']
    list_filter = ['status', 'is_active', 'city']
    search_fields = ['name', 'city']