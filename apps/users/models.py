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

    role              = models.CharField(max_length=20, choices=Role.choices, default=Role.BUYER)
    phone             = models.CharField(max_length=20, blank=True)
    avatar            = models.ImageField(upload_to='avatars/', blank=True, null=True)
    city              = models.CharField(max_length=100, blank=True)
    address           = models.TextField(blank=True)
    language_pref     = models.CharField(max_length=10, choices=Language.choices, default=Language.FRENCH)
    is_verified       = models.BooleanField(default=False)
    orange_money_number = models.CharField(max_length=20, blank=True)
    moov_money_number   = models.CharField(max_length=20, blank=True)
    wave_number         = models.CharField(max_length=20, blank=True)

    # Géolocalisation
    latitude          = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True,
                                           verbose_name=_('Latitude'))
    longitude         = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True,
                                           verbose_name=_('Longitude'))
    location_updated  = models.DateTimeField(null=True, blank=True,
                                             verbose_name=_('Dernière mise à jour de la localisation'))

    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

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
    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    label      = models.CharField(max_length=50)
    recipient  = models.CharField(max_length=200)
    phone      = models.CharField(max_length=20)
    street     = models.CharField(max_length=255)
    city       = models.CharField(max_length=100)
    country    = models.CharField(max_length=100, default='Burkina Faso')
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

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