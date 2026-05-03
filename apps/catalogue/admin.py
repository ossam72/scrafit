from django.contrib import admin
from .models import (
    Category, Product, ProductImage, Review,
    Cart, CartItem, EssentialCategory, Brand,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    fields = ['image', 'alt_text', 'is_main', 'order']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'is_active']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display    = ['name', 'seller', 'category', 'price', 'stock', 'status']
    list_filter     = ['status', 'is_featured', 'category']
    search_fields   = ['name', 'sku']
    prepopulated_fields = {'slug': ('name',)}
    inlines         = [ProductImageInline]
    list_editable   = ['status']
    readonly_fields = ['views_count', 'created_at', 'updated_at']


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display  = ['product', 'is_main', 'order']
    list_filter   = ['is_main']
    list_editable = ['is_main', 'order']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display  = ['product', 'user', 'rating', 'is_approved', 'created_at']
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