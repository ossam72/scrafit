from django.db import models
from django.contrib.postgres.search import SearchVectorField
from django.contrib.postgres.indexes import GinIndex
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.utils.text import slugify
from django.conf import settings
from django.utils import timezone
import uuid


class Category(models.Model):
    name        = models.CharField(max_length=200)
    slug        = models.SlugField(unique=True, max_length=220)
    parent      = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='children')
    description = models.TextField(blank=True)
    image       = models.ImageField(upload_to='categories/', blank=True, null=True)
    icon        = models.CharField(max_length=50, default='📦',
                                     help_text=_('Emoji ou classe Tabler icon pour le mega-menu'))
    banner      = models.ImageField(upload_to='categories/banners/', blank=True, null=True,
                                     help_text=_('Bannière large pour la page catégorie'))
    is_featured = models.BooleanField(default=False, help_text=_('Mise en avant dans le mega-menu'))
    order       = models.PositiveSmallIntegerField(default=0)
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Catégorie')
        verbose_name_plural = _('Catégories')
        ordering = ['order', 'name']

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def level(self):
        """0 = département racine, 1 = sous-catégorie, etc."""
        return 0 if not self.parent else self.parent.level + 1

    @property
    def full_path(self):
        if self.parent:
            return f"{self.parent.full_path} / {self.name}"
        return self.name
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


class PilierProductManager(models.Manager):
    """Manager dédié pour filtrer les produits par pilier Polyraaga."""

    def for_pilier(self, pilier):
        qs = self.filter(status='active')
        if pilier and pilier != 'global':
            qs = qs.filter(pilier=pilier)
        return qs.select_related('category', 'seller')


class Product(models.Model):
    class Pilier(models.TextChoices):
        GLOBAL  = 'global',  _('Polyraaga — Marketplace générale')
        MEEBO   = 'meebo',   _('PolyMeebo — Construction & Co-achat')
        LAAFI   = 'laafi',   _('PolyMinute — Pharmacie & livraison 60 min')
        SERVICE = 'service', _('Polyservice — Prestations & Artisans')
        RIIBO   = 'riibo',   _('PolyRiibo — Courses & épicerie')
        TRAVEL  = 'travel',  _('PolyTravel — Voyages & billets')

    class Status(models.TextChoices):
        DRAFT     = 'draft',    _('Brouillon')
        ACTIVE    = 'active',    _('Actif')
        SUSPENDED = 'suspended', _('Suspendu')
        SOLD_OUT  = 'sold_out',  _('Épuisé')

    id     = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='products', limit_choices_to={'role': 'seller'},
    )
    pilier = models.CharField(
        max_length=20,
        choices=Pilier.choices,
        default=Pilier.GLOBAL,
        db_index=True,
        verbose_name=_('Pilier'),
        help_text=_('Univers Polyraaga auquel ce produit appartient.'),
    )
    category    = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name        = models.CharField(max_length=300)
    slug        = models.SlugField(unique=True, max_length=320)
    description = models.TextField()
    price = models.DecimalField(
        max_digits=12, decimal_places=0,
        help_text=_('Prix en FCFA'),
    )
    compare_price = models.DecimalField(
        max_digits=12, decimal_places=0, null=True, blank=True,
        help_text=_('Prix barré (ancien prix)'),
    )
    stock = models.PositiveIntegerField(default=0)
    unit  = models.CharField(max_length=50, default='unité', help_text=_('Ex: kg, litre, sac, paquet'))
    sku   = models.CharField(max_length=100, unique=True, blank=True)
    status      = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    is_featured = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    search_vector = SearchVectorField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PilierProductManager()

    class Meta:
        verbose_name = _('Produit')
        verbose_name_plural = _('Produits')
        ordering = ['-created_at']
        indexes = [
            GinIndex(fields=['search_vector']),
            models.Index(fields=['status', 'is_featured']),
            models.Index(fields=['category', 'status']),
            models.Index(fields=['pilier', 'status']),
            models.Index(fields=['pilier', 'status', '-created_at']),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name='product_price_non_negative'),
            models.CheckConstraint(condition=models.Q(stock__gte=0), name='product_stock_non_negative'),
        ]

    def __str__(self):
        return f"{self.get_pilier_display()} · {self.name}"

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
        return bool(self.compare_price and self.compare_price > self.price)

    @property
    def discount_percent(self):
        if self.is_on_sale and self.compare_price and self.compare_price > 0:
            return int((1 - self.price / self.compare_price) * 100)
        return 0

    @property
    def is_low_stock(self):
        return 0 < self.stock <= 5

    @property
    def is_out_of_stock(self):
        return self.stock == 0

    @property
    def main_image(self):
        return self.images.filter(is_main=True).first() or self.images.first()

    @property
    def avg_rating(self):
        reviews = self.reviews.filter(is_approved=True)
        if reviews.exists():
            return round(sum(r.rating for r in reviews) / reviews.count(), 1)
        return 0

    @property
    def reviews_count(self):
        return self.reviews.filter(is_approved=True).count()
    
    # ═══ Étiquette plateforme (façon Flipkart / Flipkart Minutes) ═══
    PLATFORM_LABELS = {
        'global':  ('Polyraaga',   '#2D9B6F'),
        'meebo':   ('Polyraaga',   '#2D9B6F'),   # BTP = catégorie dans Polyraaga
        'laafi':   ('PolyMinute',  '#E8820C'),   # santé/pharmacie = livraison rapide
        'service': ('Polyservice', '#2d5ad6'),
    }

    @property
    def platform_label(self):
        return self.PLATFORM_LABELS.get(self.pilier, ('Polyraaga', '#2D9B6F'))[0]

    @property
    def platform_color(self):
        return self.PLATFORM_LABELS.get(self.pilier, ('Polyraaga', '#2D9B6F'))[1]

    @property
    def has_variants(self):
        return self.variants.filter(is_active=True).exists()

    @property
    def total_stock(self):
        if self.has_variants:
            return sum(v.stock for v in self.variants.filter(is_active=True))
        return self.stock

    def increment_views(self):
        Product.objects.filter(pk=self.pk).update(views_count=models.F('views_count') + 1)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('catalogue:product_detail', kwargs={'slug': self.slug})


class Attribute(models.Model):
    """
    Type d'attribut réutilisable dans tout le catalogue : "Couleur", "Taille".
    Un seul jeu d'attributs partagé, comme chez Amazon/Shopify.
    """
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(unique=True, max_length=60, blank=True)

    class Meta:
        verbose_name = _('Attribut')
        verbose_name_plural = _('Attributs')
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class AttributeValue(models.Model):
    """Valeur concrète d'un attribut : "Noir", "XL", "1L"."""
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE, related_name='values')
    value = models.CharField(max_length=50)
    hex_color = models.CharField(
        max_length=7, blank=True,
        help_text=_('Optionnel — pour afficher une pastille couleur, ex: #1A1A1A')
    )

    class Meta:
        verbose_name = _('Valeur d\'attribut')
        verbose_name_plural = _('Valeurs d\'attribut')
        unique_together = ('attribute', 'value')
        ordering = ['attribute', 'value']

    def __str__(self):
        return f"{self.attribute.name}: {self.value}"


class ProductVariant(models.Model):
    """
    Une déclinaison concrète et vendable d'un produit (ex: Casque XY — Noir).
    Stock, prix et SKU indépendants. Si price_override est vide, le prix
    du produit parent s'applique.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    attribute_values = models.ManyToManyField(AttributeValue, related_name='variants', blank=True)
    sku = models.CharField(max_length=100, unique=True, blank=True)
    price_override = models.DecimalField(
        max_digits=12, decimal_places=0, null=True, blank=True,
        help_text=_('Laisser vide pour utiliser le prix du produit parent')
    )
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Variante')
        verbose_name_plural = _('Variantes')
        ordering = ['created_at']
        constraints = [
            models.CheckConstraint(condition=models.Q(stock__gte=0), name='variant_stock_non_negative'),
        ]

    def save(self, *args, **kwargs):
        if not self.sku:
            self.sku = f"VAR-{str(self.id)[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} — {self.display_attributes}"

    @property
    def display_attributes(self):
        return ", ".join(av.value for av in self.attribute_values.all())

    @property
    def price(self):
        return self.price_override if self.price_override is not None else self.product.price

    @property
    def is_low_stock(self):
        return 0 < self.stock <= 5

    @property
    def is_out_of_stock(self):
        return self.stock == 0

    @property
    def main_image(self):
        return self.images.filter(is_main=True).first() or self.images.first() or self.product.main_image


class ProductImage(models.Model):
    product  = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    variant  = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, null=True, blank=True, related_name='images'
    )
    image    = models.ImageField(upload_to='products/')
    alt_text = models.CharField(max_length=200, blank=True)
    is_main  = models.BooleanField(default=False)
    order    = models.PositiveSmallIntegerField(default=0)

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
                                     help_text=_('Icône emoji ou nom FontAwesome (ex: fa-shopping-cart) — repli si pas de photo'))
    image       = models.ImageField(upload_to='categories/essentials/', null=True, blank=True,
                                     help_text=_('Photo carrée — prioritaire sur l\'icône si renseignée'))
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
    
    

    def get_target_url(self):
        if self.link_url:
            return self.link_url
        if self.category:
            return reverse('catalogue:product_list') + f'?categorie={self.category.slug}'
        return reverse('catalogue:product_list') + f'?categorie={self.slug}'

    @property
    def image_url(self):
        if self.image:
            return self.image.url
        return None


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
    delivery_fee = models.PositiveIntegerField(default=0, verbose_name=_('Frais de livraison (FCFA)'),
                                               help_text=_('Tarif de livraison dans cette zone'))
    free_delivery_threshold = models.PositiveIntegerField(default=0, verbose_name=_('Livraison gratuite dès (FCFA)'),
                                               help_text=_('0 = pas de seuil, jamais gratuit automatiquement'))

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
    verified_purchase = models.BooleanField(default=False, verbose_name=_('Achat vérifié'))
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Avis')
        verbose_name_plural = _('Avis')
        unique_together = ['product', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} — {self.product.name} ({self.rating}/5)"


class ReviewImage(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='images')
    image  = models.ImageField(upload_to='reviews/%Y/%m/')

    class Meta:
        verbose_name = _("Photo d'avis")
        verbose_name_plural = _("Photos d'avis")

    def __str__(self):
        return f"Photo — {self.review}"
    
    
    


class Cart(models.Model):
    user         = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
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
    cart     = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product  = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['cart', 'product']

    def __str__(self):
        return f"{self.quantity}x {self.product.name}"

    @property
    def subtotal(self):
        return self.product.price * self.quantity


class GroupBuy(models.Model):
    """Groupement d'achat PolyMeebo."""
    class Status(models.TextChoices):
        COLLECTING = 'collecting', _('En collecte de participants')
        CONFIRMED  = 'confirmed',  _('Seuil atteint — commande groupée lancée')
        DELIVERED  = 'delivered',  _('Livré')
        CANCELLED  = 'cancelled',  _('Annulé')

    product         = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='group_buys')
    city            = models.CharField(max_length=100, default='Ouagadougou')
    target_qty      = models.PositiveIntegerField(help_text=_('Quantité cible pour déclencher le prix groupé'))
    current_qty     = models.PositiveIntegerField(default=0)
    unit_price_normal = models.DecimalField(max_digits=12, decimal_places=0, help_text=_('Prix unitaire normal'))
    unit_price_group  = models.DecimalField(max_digits=12, decimal_places=0, help_text=_('Prix unitaire groupé (réduit)'))
    status          = models.CharField(max_length=20, choices=Status.choices, default=Status.COLLECTING)
    deadline        = models.DateTimeField(null=True, blank=True, help_text=_('Date limite pour rejoindre'))
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Groupement d\'achat')
        verbose_name_plural = _('Groupements d\'achat')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'city']),
            models.Index(fields=['product', 'status']),
        ]

    def __str__(self):
        return f"Groupe {self.product.name} — {self.city} ({self.current_qty}/{self.target_qty})"

    @property
    def progress_percent(self):
        if self.target_qty == 0:
            return 0
        return min(int((self.current_qty / self.target_qty) * 100), 100)

    @property
    def remaining_spots(self):
        return max(self.target_qty - self.current_qty, 0)

    @property
    def is_open(self):
        from django.utils import timezone
        if self.status != 'collecting':
            return False
        if self.deadline and timezone.now() > self.deadline:
            return False
        return True

    @property
    def discount_percent(self):
        if self.unit_price_normal > 0:
            return int((1 - self.unit_price_group / self.unit_price_normal) * 100)
        return 0

    def check_and_confirm(self):
        if self.current_qty >= self.target_qty and self.status == 'collecting':
            self.status = 'confirmed'
            self.save(update_fields=['status', 'updated_at'])
            return True
        return False


class GroupBuyParticipant(models.Model):
    """Un utilisateur qui rejoint un groupement d'achat."""
    group_buy  = models.ForeignKey(GroupBuy, on_delete=models.CASCADE, related_name='participants')
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='group_participations')
    quantity   = models.PositiveIntegerField(default=1)
    joined_at  = models.DateTimeField(auto_now_add=True)
    phone      = models.CharField(max_length=20, blank=True)
    notified   = models.BooleanField(default=False)

    class Meta:
        verbose_name = _('Participant groupement')
        unique_together = ['group_buy', 'user']
        ordering = ['joined_at']

    def __str__(self):
        return f"{self.user} → {self.group_buy}"


class WishlistItem(models.Model):
    """
    Un utilisateur exprime son intérêt pour un produit.
    Quand 20+ personnes d'une même ville font de même → GroupDemand déclenché.
    """
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wishlist')
    product    = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlist_items')
    city       = models.CharField(max_length=100, default='Ouagadougou')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'product']
        verbose_name = _('Intention d\'achat')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} → {self.product.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Vérifie si on atteint le seuil de groupe
        GroupDemand.check_and_create(self.product, self.city)


class GroupDemand(models.Model):
    """
    Demande collective déclenchée automatiquement quand le seuil est atteint.
    """
    class Status(models.TextChoices):
        FORMING   = 'forming',   _('En formation')
        ACTIVE    = 'active',    _('Offre active')
        COMPLETED = 'completed', _('Complété')
        EXPIRED   = 'expired',   _('Expiré')

    product        = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='group_demands')
    city           = models.CharField(max_length=100)
    status         = models.CharField(max_length=20, choices=Status.choices, default=Status.FORMING)
    threshold      = models.PositiveIntegerField(default=20, help_text='Nombre de personnes requis')
    current_count  = models.PositiveIntegerField(default=0)
    group_price    = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True,
                                          help_text='Prix groupé négocié (FCFA)')
    discount_pct   = models.PositiveIntegerField(default=0, help_text='% réduction groupe')
    expires_at     = models.DateTimeField(null=True, blank=True)
    created_at     = models.DateTimeField(auto_now_add=True)
    activated_at   = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _('Demande groupée')
        ordering = ['-created_at']

    def __str__(self):
        return f"Groupe {self.product.name} — {self.city} ({self.current_count}/{self.threshold})"

    @property
    def progress_pct(self):
        if self.threshold == 0:
            return 0
        return min(int(self.current_count / self.threshold * 100), 100)

    @property
    def remaining(self):
        return max(self.threshold - self.current_count, 0)

    @classmethod
    def check_and_create(cls, product, city):
        """
        Appelé à chaque nouvelle intention d'achat.
        Crée ou met à jour la demande groupée.
        """
        from django.utils import timezone
        from datetime import timedelta

        count = WishlistItem.objects.filter(product=product, city=city).count()

        demand, created = cls.objects.get_or_create(
            product=product,
            city=city,
            status__in=[cls.Status.FORMING, cls.Status.ACTIVE],
            defaults={'current_count': count, 'threshold': 20}
        )

        demand.current_count = count
        demand.save(update_fields=['current_count'])

        # Seuil atteint → activation
        if count >= demand.threshold and demand.status == cls.Status.FORMING:
            demand.status       = cls.Status.ACTIVE
            demand.activated_at = timezone.now()
            demand.expires_at   = timezone.now() + timedelta(days=7)
            # Prix groupé = -20% automatique
            demand.discount_pct = 20
            if product.price:
                demand.group_price = int(product.price * 0.80)
            demand.save()
            

class ResellerLink(models.Model):
    """
    Lien de revente façon Meesho : N'IMPORTE QUEL utilisateur (pas besoin
    d'être vendeur) peut générer ce lien pour un produit, le partager sur
    WhatsApp (sans prix, sans mention de Polyraaga), et toucher une marge
    quand un client commande via lui.
    """
    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reseller   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reseller_links')
    product    = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reseller_links')
    code       = models.CharField(max_length=12, unique=True, editable=False)
    clicks     = models.PositiveIntegerField(default=0)
    orders_count = models.PositiveIntegerField(default=0)
    margin     = models.PositiveIntegerField(default=0, verbose_name=_('Marge du revendeur (FCFA)'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Lien de revente')
        verbose_name_plural = _('Liens de revente')
        unique_together = [('reseller', 'product')]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.reseller} revend {self.product.name} ({self.code})"

    def save(self, *args, **kwargs):
        if not self.code:
            import secrets
            self.code = secrets.token_urlsafe(6).replace('_', '').replace('-', '')[:8]
        super().save(*args, **kwargs)


class Banner(models.Model):
    """
    Bannière réutilisable — promo (vente flash, produit en avant) ou
    éditoriale (annonce, campagne, pub vendeur/marque), gérée entièrement
    depuis l'admin, sans jamais toucher au code.

    `placement` est un texte libre (« emplacement ») — pas une liste figée.
    Chaque page choisit quel(s) emplacement(s) elle affiche via
    {% include 'includes/banners_slot.html' with slot='mon_emplacement' %}.
    Ça donne une liberté totale : header, milieu de page catégorie, fiche
    produit, panier, n'importe où — il suffit d'inventer un nom
    d'emplacement ici et de l'appeler depuis le bon template.
    """
    COMMON_PLACEMENTS = [
        ('home_hero', 'Accueil — grand hero'),
        ('home_mid', 'Accueil — milieu de page'),
        ('global_header', 'Partout — bandeau sous le header'),
        ('category_top', 'Page catégorie — en haut'),
        ('product_page', 'Fiche produit — sous les infos'),
        ('cart_page', 'Panier — au-dessus du récapitulatif'),
    ]

    class Kind(models.TextChoices):
        PROMO = 'promo', _('Promo / vente flash')
        EDITORIAL = 'editorial', _('Éditoriale / annonce')
        SELLER_AD = 'seller_ad', _('Publicité vendeur / marque')

    title      = models.CharField(max_length=150)
    subtitle   = models.CharField(max_length=250, blank=True)
    image      = models.ImageField(upload_to='banners/%Y/%m/')
    link_url   = models.CharField(max_length=300, blank=True, help_text=_('URL relative ou absolue au clic'))
    cta_label  = models.CharField(max_length=50, blank=True, default=_('Découvrir'))
    bg_color   = models.CharField(max_length=7, blank=True, default='#2A55E5', help_text=_('Couleur de fond, ex: #2A55E5'))

    placement  = models.CharField(
        max_length=50, default='home_hero', db_index=True,
        help_text=_("Emplacement libre — ex: home_hero, product_page, category_top... "
                    "invente le nom que tu veux, tant que le template correspondant l'appelle.")
    )
    kind       = models.CharField(max_length=10, choices=Kind.choices, default=Kind.EDITORIAL)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='submitted_banners',
        help_text=_('Vendeur/marque à l\'origine de cette pub, le cas échéant')
    )

    is_active  = models.BooleanField(default=True)
    order      = models.PositiveIntegerField(default=0)
    starts_at  = models.DateTimeField(null=True, blank=True)
    ends_at    = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Bannière')
        verbose_name_plural = _('Bannières')
        ordering = ['order', '-created_at']

    def __str__(self):
        return f"{self.title} — {self.placement}"

    def is_live(self):
        now = timezone.now()
        if self.starts_at and now < self.starts_at:
            return False
        if self.ends_at and now > self.ends_at:
            return False
        return self.is_active
    
    