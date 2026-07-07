from django.contrib import admin
from .models import (
    Category, Product, ProductImage, Review,
<<<<<<< HEAD
    Cart, CartItem, GroupBuy, GroupBuyParticipant,
    WishlistItem, GroupDemand
)
=======
    Cart, CartItem, EssentialCategory, Brand,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    fields = ['image', 'alt_text', 'is_main', 'order']

>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display  = ['name', 'parent', 'is_active']
    list_filter   = ['is_active', 'parent']
    search_fields = ['name']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display  = ['name', 'pilier', 'category', 'price', 'stock', 'status', 'is_featured']
    list_filter   = ['pilier', 'status', 'is_featured', 'category']
    search_fields = ['name', 'sku', 'description']
    list_editable = ['status', 'is_featured', 'stock']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['views_count', 'created_at', 'updated_at']


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['product', 'is_main', 'order']
    list_filter  = ['is_main']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display  = ['product', 'user', 'rating', 'is_approved', 'created_at']
<<<<<<< HEAD
    list_filter   = ['is_approved', 'rating']
    list_editable = ['is_approved']
    search_fields = ['product__name', 'user__email']


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['user', 'session_id', 'created_at']


@admin.register(GroupBuy)
class GroupBuyAdmin(admin.ModelAdmin):
    list_display  = ['product', 'city', 'current_qty', 'target_qty', 'status', 'deadline']
    list_filter   = ['status', 'city']
    search_fields = ['product__name']


@admin.register(GroupDemand)
class GroupDemandAdmin(admin.ModelAdmin):
    list_display  = ['product', 'city', 'current_count', 'threshold', 'status', 'discount_pct']
    list_filter   = ['status', 'city']
    search_fields = ['product__name']


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'city', 'created_at']
    list_filter  = ['city']
=======
    list_editable = ['is_approved']


@admin.register(EssentialCategory)
class EssentialCategoryAdmin(admin.ModelAdmin):
    list_display        = ['name', 'promo_label', 'order', 'is_active']
    list_editable       = ['order', 'is_active']
    list_filter         = ['is_active']
    prepopulated_fields = {'slug': ('name',)}
    search_fields       = ['name']


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display        = ['name', 'is_official', 'is_featured', 'order']
    list_editable       = ['is_featured', 'order']
    list_filter         = ['is_official', 'is_featured']
    prepopulated_fields = {'slug': ('name',)}
    filter_horizontal   = ['products']
    search_fields       = ['name']
    readonly_fields     = ['products_count']

    def products_count(self, obj):
        return obj.products.filter(status='active').count()
    products_count.short_description = 'Produits actifs'
>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36
