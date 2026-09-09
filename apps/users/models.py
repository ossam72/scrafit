"""
Scrafit — Modèle User
Utilisateur personnalisé avec rôles : acheteur, vendeur, agent_prix, admin
"""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    class Role(models.TextChoices):
        BUYER  = 'buyer',  _('Acheteur')
        SELLER = 'seller', _('Vendeur')
        AGENT  = 'agent',  _('Agent terrain')
        ADMIN  = 'admin',  _('Administrateur')

    class Language(models.TextChoices):
        FRENCH = 'fr',     'Français'
        MOORE  = 'moore',  'Mooré'
        DIOULA = 'dioula', 'Dioula'

    role                = models.CharField(max_length=20, choices=Role.choices, default=Role.BUYER)
    phone               = models.CharField(max_length=20, blank=True)
    avatar              = models.ImageField(upload_to='avatars/', blank=True, null=True)
    city                = models.CharField(max_length=100, blank=True)
    address             = models.TextField(blank=True)
    language_pref       = models.CharField(max_length=10, choices=Language.choices, default=Language.FRENCH)
    is_verified         = models.BooleanField(default=False)
    orange_money_number = models.CharField(max_length=20, blank=True)
    moov_money_number   = models.CharField(max_length=20, blank=True)
    wave_number         = models.CharField(max_length=20, blank=True)

    # Géolocalisation
    latitude            = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True,
                                             verbose_name=_('Latitude'))
    longitude           = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True,
                                             verbose_name=_('Longitude'))
    location_updated    = models.DateTimeField(null=True, blank=True,
                                               verbose_name=_('Dernière mise à jour de la localisation'))
    # Préférences de notification
    notify_email         = models.BooleanField(default=True, verbose_name=_('Notifications par email'))
    notify_sms           = models.BooleanField(default=True, verbose_name=_('Notifications par SMS'))
    notify_promotions    = models.BooleanField(default=True, verbose_name=_('Offres et promotions'))
    notify_order_updates = models.BooleanField(default=True, verbose_name=_('Suivi de commande'))

    shop_name        = models.CharField(max_length=150, blank=True, verbose_name=_('Nom de la boutique'))
    shop_tagline      = models.CharField(max_length=200, blank=True, verbose_name=_('Slogan'))
    shop_description = models.TextField(blank=True, verbose_name=_('Description de la boutique'))
    shop_logo        = models.ImageField(upload_to='sellers/logos/', blank=True, null=True)
    shop_banner       = models.ImageField(upload_to='sellers/banners/', blank=True, null=True)

    created_at          = models.DateTimeField(auto_now_add=True)
    updated_at          = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Utilisateur')
        verbose_name_plural = _('Utilisateurs')
        ordering = ['-date_joined']

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_seller(self):
        return self.role == self.Role.SELLER

    @property
    def is_agent(self):
        return self.role == self.Role.AGENT


class Address(models.Model):
    user        = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    label       = models.CharField(max_length=50)
    recipient   = models.CharField(max_length=200)
    phone       = models.CharField(max_length=20)
    street      = models.CharField(max_length=255)
    city        = models.CharField(max_length=100)
    country     = models.CharField(max_length=100, default='Burkina Faso')
    is_default  = models.BooleanField(default=False)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Adresse')
        verbose_name_plural = _('Adresses')
        ordering = ['-is_default', '-created_at']

    def __str__(self):
        return f"{self.label} — {self.street}, {self.city}"

    def save(self, *args, **kwargs):
        if self.is_default:
            Address.objects.filter(user=self.user, is_default=True).update(is_default=False)
        super().save(*args, **kwargs)


class WhatsAppSession(models.Model):
    whatsapp_number = models.CharField(max_length=20, unique=True)
    current_mode = models.CharField(
        max_length=10,
        choices=[
            ("BOT", "Bot"),
            ("HUMAN", "Humain"),
        ],
        default="BOT",
    )

    assigned_agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_whatsapp_sessions",
    )

    last_interaction = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.whatsapp_number


class Alert(models.Model):
    class AlertType(models.TextChoices):
        NEW_ORDER = 'new_order', _('Nouvelle vente')
        MARGIN_PAID = 'margin_paid', _('Marge de revente versée')
        GROUP_BUY_CONFIRMED = 'group_buy_confirmed', _('Groupement confirmé')
        LOW_STOCK = 'low_stock', _('Stock bas')
        REVIEW_RECEIVED = 'review_received', _('Nouvel avis reçu')
        ORDER_DELIVERED = 'order_delivered', _('Commande livrée')

    recipient  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='alerts')
    alert_type = models.CharField(max_length=30, choices=AlertType.choices, db_index=True)
    title      = models.CharField(max_length=200)
    body       = models.CharField(max_length=300, blank=True)
    link_url   = models.CharField(max_length=300, blank=True)
    is_read    = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _('Alerte')
        verbose_name_plural = _('Alertes')
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} → {self.recipient}'


class AlertPreference(models.Model):
    user         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='alert_preferences')
    alert_type   = models.CharField(max_length=30, choices=Alert.AlertType.choices)
    in_app_enabled   = models.BooleanField(default=True)
    whatsapp_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name = _('Préférence d\'alerte')
        verbose_name_plural = _('Préférences d\'alerte')
        unique_together = [('user', 'alert_type')]

    def __str__(self):
        return f'{self.user} — {self.alert_type}'