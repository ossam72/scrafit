from django.contrib import admin
from .models import (
    Category, Product, ProductImage, Review,
    Cart, CartItem, GroupBuy, GroupBuyParticipant,
    WishlistItem, GroupDemand
)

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