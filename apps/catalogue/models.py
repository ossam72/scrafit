"""
Scrafit — Modèles Catalogue
Category, Product, ProductImage, Review
"""

from django.db import models
from django.contrib.postgres.search import SearchVectorField
from django.contrib.postgres.indexes import GinIndex
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.utils.text import slugify
from django.conf import settings
import uuid


class Category(models.Model):
    name        = models.CharField(max_length=200)
    slug        = models.SlugField(unique=True, max_length=220)
    parent      = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='children')
    description = models.TextField(blank=True)
    image       = models.ImageField(upload_to='categories/', blank=True, null=True)
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Catégorie')
        verbose_name_plural = _('Catégories')
        ordering = ['name']

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Product(models.Model):
    class Status(models.TextChoices):
        DRAFT     = 'draft',     _('Brouillon')
        ACTIVE    = 'active',    _('Actif')
        SUSPENDED = 'suspended', _('Suspendu')
        SOLD_OUT  = 'sold_out',  _('Épuisé')

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    seller      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name='products', limit_choices_to={'role': 'seller'})
    category    = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name        = models.CharField(max_length=300)
    slug        = models.SlugField(unique=True, max_length=320)
    description = models.TextField()
    price       = models.DecimalField(max_digits=12, decimal_places=0,
                                      help_text=_('Prix en FCFA'))
    compare_price = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True,
                                        help_text=_('Prix barré (ancien prix)'))
    stock       = models.PositiveIntegerField(default=0)
    unit        = models.CharField(max_length=50, default='unité',
                                   help_text=_('Ex: kg, litre, sac, paquet'))
    sku         = models.CharField(max_length=100, unique=True, blank=True)
    status      = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    is_featured = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    # Recherche full-text PostgreSQL
    search_vector = SearchVectorField(null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Produit')
        verbose_name_plural = _('Produits')
        ordering = ['-created_at']
        indexes = [
            GinIndex(fields=['search_vector']),
            models.Index(fields=['status', 'is_featured']),
            models.Index(fields=['category', 'status']),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        if not self.sku:
            self.sku = f"SCR-{str(self.id)[:8].upper()}"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('catalogue:product_detail', kwargs={'slug': self.slug})

    @property
    def is_on_sale(self):
        return self.compare_price and self.compare_price > self.price

    @property
    def discount_percent(self):
        if self.is_on_sale and self.compare_price and self.compare_price > 0:
            return int((1 - self.price / self.compare_price) * 100)
        return 0

    @property
    def main_image(self):
        img = self.images.filter(is_main=True).first()
        return img or self.images.first()

    @property
    def avg_rating(self):
        reviews = self.reviews.filter(is_approved=True)
        if reviews.exists():
            return round(sum(r.rating for r in reviews) / reviews.count(), 1)
        return 0

    def increment_views(self):
        Product.objects.filter(pk=self.pk).update(views_count=models.F('views_count') + 1)


class ProductImage(models.Model):
    product    = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image      = models.ImageField(upload_to='products/')
    alt_text   = models.CharField(max_length=200, blank=True)
    is_main    = models.BooleanField(default=False)
    order      = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order']

    def save(self, *args, **kwargs):
        if self.is_main:
            ProductImage.objects.filter(product=self.product, is_main=True).update(is_main=False)
        super().save(*args, **kwargs)


class EssentialCategory(models.Model):
    """Vignettes rondes 'Tous vos essentiels' affichées sur l'accueil."""
    name        = models.CharField(max_length=120, help_text=_('Ex: Cuisine, Mode, Gaming...'))
    slug        = models.SlugField(unique=True, max_length=140)
    icon        = models.CharField(max_length=50, default='📦',
                                     help_text=_('Icône emoji ou nom FontAwesome (ex: fa-shopping-cart)'))
    promo_label = models.CharField(max_length=60, blank=True,
                                    help_text=_("Ex: Jusqu'à -60%, à partir de 800dhs"))
    link_url    = models.CharField(max_length=300, blank=True,
                                    help_text=_('URL ou slug de catégorie (laisser vide pour utiliser le slug)'))
    category    = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='essentials',
                                     help_text=_('Catégorie liée (optionnel)'))
    order       = models.PositiveSmallIntegerField(default=0)
    is_active   = models.BooleanField(default=True)

    class Meta:
        verbose_name = _('Essentiel')
        verbose_name_plural = _('Tous vos essentiels')
        ordering = ['order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_target_url(self):
        if self.link_url:
            return self.link_url
        if self.category:
            return reverse('catalogue:product_list') + f'?categorie={self.category.slug}'
        return reverse('catalogue:product_list') + f'?categorie={self.slug}'


class ServiceZone(models.Model):
    """Zone géographique de service avec statut d'approbation."""

    class Status(models.TextChoices):
        PENDING = 'pending', _('En attente d\'approbation')
        APPROVED = 'approved', _('Approuvée - Service disponible')
        COMING_SOON = 'coming_soon', _('Bientôt disponible')
        REJECTED = 'rejected', _('Rejetée')

    name        = models.CharField(max_length=200, verbose_name=_('Nom de la zone'),
                                  help_text=_('Ex: Ouagadougou Centre, Bobo-Dioulasso, Koudougou...'))
    slug        = models.SlugField(unique=True, max_length=220)
    description = models.TextField(blank=True, verbose_name=_('Description'))

    # Coordonnées géographiques
    latitude    = models.DecimalField(max_digits=9, decimal_places=6, verbose_name=_('Latitude'))
    longitude   = models.DecimalField(max_digits=9, decimal_places=6, verbose_name=_('Longitude'))
    radius_km   = models.PositiveIntegerField(default=5, verbose_name=_('Rayon en km'),
                                               help_text=_('Rayon de couverture de la zone'))

    # Statut et gestion
    status      = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    is_active   = models.BooleanField(default=True, verbose_name=_('Zone active'))
    payment_allowed = models.BooleanField(default=True, verbose_name=_('Paiement autorisé'),
                                          help_text=_('Le paiement est-il autorisé même si le service n\'est pas disponible ?'))

    # Métadonnées
    city        = models.CharField(max_length=100, default='Ouagadougou', verbose_name=_('Ville'))
    region      = models.CharField(max_length=100, blank=True, verbose_name=_('Région'))
    country     = models.CharField(max_length=100, default='Burkina Faso', verbose_name=_('Pays'))

    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Zone de service')
        verbose_name_plural = _('Zones de service')
        ordering = ['country', 'city', 'name']

    def __str__(self):
        return f"{self.name} ({self.city}) - {self.get_status_display()}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(f"{self.name}-{self.city}")
        super().save(*args, **kwargs)

    def is_point_in_zone(self, lat, lng):
        """Vérifie si un point (lat, lng) est dans cette zone."""
        from math import radians, sin, cos, sqrt, atan2

        # Distance haversine en km
        R = 6371  # Rayon de la Terre en km

        lat1, lng1 = radians(float(self.latitude)), radians(float(self.longitude))
        lat2, lng2 = radians(float(lat)), radians(float(lng))

        dlat = lat2 - lat1
        dlng = lng2 - lng1

        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlng/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        distance = R * c

        return distance <= self.radius_km

    def service_available(self):
        """Retourne True si le service est disponible dans cette zone."""
        return self.status == self.Status.APPROVED and self.is_active


class Brand(models.Model):
    """Boutique officielle (ex: L'Oréal, Xiaomi, SEB...)."""
    name        = models.CharField(max_length=150)
    slug        = models.SlugField(unique=True, max_length=170)
    icon        = models.CharField(max_length=50, default='🏪',
                                     help_text=_('Icône emoji ou nom FontAwesome (ex: fa-store)'))
    logo        = models.ImageField(upload_to='brands/logos/', blank=True, null=True)
    banner_url  = models.URLField(blank=True, help_text=_('URL de la bannière'))
    description = models.TextField(blank=True)
    tagline     = models.CharField(max_length=200, blank=True,
                                     help_text=_('Ex: "Beauté professionnelle à domicile"'))
    background  = models.CharField(max_length=20, default='#1a6b3a',
                                     help_text=_('Couleur de fond de la vignette (#hex)'))
    is_official = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False,
                                       help_text=_('Afficher sur la page d\'accueil'))
    order       = models.PositiveSmallIntegerField(default=0)
    products    = models.ManyToManyField(Product, blank=True, related_name='brands')
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Boutique officielle')
        verbose_name_plural = _('Boutiques officielles')
        ordering = ['order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def products_count(self):
        return self.products.count()

    def get_absolute_url(self):
        return reverse('catalogue:brand_detail', kwargs={'slug': self.slug})


class Review(models.Model):
    product     = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating      = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    title       = models.CharField(max_length=200, blank=True)
    comment     = models.TextField()
    is_approved = models.BooleanField(default=False)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Avis')
        verbose_name_plural = _('Avis')
        unique_together = ['product', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} — {self.product.name} ({self.rating}/5)"


class Cart(models.Model):
    """Panier (session ou utilisateur connecté)."""
    user       = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                       null=True, blank=True, related_name='cart')
    session_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Panier')

    def __str__(self):
        owner = self.user or f"Session {self.session_id[:8]}"
        return f"Panier de {owner}"

    @property
    def total(self):
        return sum(item.subtotal for item in self.items.all())

    @property
    def item_count(self):
        return self.items.aggregate(total=models.Sum('quantity'))['total'] or 0


class CartItem(models.Model):
    cart      = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product   = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity  = models.PositiveIntegerField(default=1)
    added_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['cart', 'product']

    def __str__(self):
        return f"{self.quantity}x {self.product.name}"

    @property
    def subtotal(self):
        return self.product.price * self.quantity
