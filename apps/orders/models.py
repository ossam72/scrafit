"""
Scrafit — Modèles Orders
Order, OrderItem, Shipment
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
import uuid


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING    = 'pending',    _('En attente de paiement')
        CONFIRMED  = 'confirmed',  _('Confirmée')
        PROCESSING = 'processing', _('En préparation')
        SHIPPED    = 'shipped',    _('Expédiée')
        DELIVERED  = 'delivered',  _('Livrée')
        CANCELLED  = 'cancelled',  _('Annulée')
        REFUNDED   = 'refunded',   _('Remboursée')

    id            = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference     = models.CharField(max_length=20, unique=True, editable=False)
    user          = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                       related_name='orders')
    status        = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    referrer_search_query = models.CharField(max_length=200, blank=True, help_text="Terme recherché qui a mené à cette commande, si connu")
    
    class PaymentMethod(models.TextChoices):
        ORANGE_MONEY_MANUAL = 'orange_money_manual', _('Orange Money')
        CASH_ON_DELIVERY    = 'cash_on_delivery',    _('Paiement à la livraison')

    payment_method = models.CharField(
        max_length=30,
        choices=PaymentMethod.choices,
        default=PaymentMethod.ORANGE_MONEY_MANUAL,
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    # Adresse de livraison (snapshot au moment de la commande)
    delivery_name    = models.CharField(max_length=200)
    delivery_phone   = models.CharField(max_length=20)
    delivery_street  = models.CharField(max_length=255)
    delivery_city    = models.CharField(max_length=100)
    delivery_country = models.CharField(max_length=100, default='Burkina Faso')

    # Montants
    subtotal         = models.DecimalField(max_digits=12, decimal_places=0)
    delivery_fee     = models.DecimalField(max_digits=10, decimal_places=0, default=0)
    support_amount   = models.DecimalField(max_digits=12, decimal_places=0, default=0,
                                           verbose_name=_('Soutien étudiant (volontaire)'))
    total            = models.DecimalField(max_digits=12, decimal_places=0)

    # Revente à marge façon Meesho — le compte connecté (order.user) est le
    # REVENDEUR, pas le client final. delivery_* ci-dessous désigne le client.
    is_reseller_order = models.BooleanField(default=False, verbose_name=_('Commande de revente'))
    reseller          = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                          null=True, blank=True, related_name='reseller_orders')
    margin_amount     = models.DecimalField(max_digits=12, decimal_places=0, default=0,
                                            verbose_name=_('Marge du revendeur'))
    margin_paid       = models.BooleanField(default=False, verbose_name=_('Marge déjà versée'))
    notes            = models.TextField(blank=True)
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)
    delivered_at     = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _('Commande')
        verbose_name_plural = _('Commandes')
        ordering = ['-created_at']

    def __str__(self):
        return f"Commande #{self.reference} — {self.user}"

    def save(self, *args, **kwargs):
        if not self.reference:
            import random, string
            self.reference = 'SCR-' + ''.join(random.choices(string.digits, k=8))
        super().save(*args, **kwargs)

    def get_status_color(self):
        colors = {
            'pending': 'warning', 'confirmed': 'info', 'processing': 'primary',
            'shipped': 'primary', 'delivered': 'success',
            'cancelled': 'danger', 'refunded': 'secondary',
        }
        return colors.get(self.status, 'secondary')


class OrderItem(models.Model):
    order          = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product_id     = models.UUIDField()
    product_name   = models.CharField(max_length=300)   # snapshot nom
    product_sku    = models.CharField(max_length=100)   # snapshot sku
    unit_price     = models.DecimalField(max_digits=12, decimal_places=0)
    quantity       = models.PositiveIntegerField()
    subtotal       = models.DecimalField(max_digits=12, decimal_places=0)
    requested_date = models.DateField(null=True, blank=True, help_text="Date souhaitée — uniquement pour les services")

    class Meta:
        verbose_name = _('Article commandé')
        verbose_name_plural = _('Articles commandés')

    def __str__(self):
        return f"{self.quantity}x {self.product_name}"

    def save(self, *args, **kwargs):
        self.subtotal = self.unit_price * self.quantity
        super().save(*args, **kwargs)


class Shipment(models.Model):
    class Method(models.TextChoices):
        MOTO    = 'moto',    _('Livraison moto')
        PICKUP  = 'pickup',  _('Retrait en boutique')
        BUS     = 'bus',     _('Bus inter-villes')

    order      = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='shipment')
    method     = models.CharField(max_length=20, choices=Method.choices, default=Method.MOTO)
    tracking   = models.CharField(max_length=100, blank=True)
    carrier    = models.CharField(max_length=100, blank=True)
    notes      = models.TextField(blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    estimated_delivery = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Livraison commande #{self.order.reference}"
