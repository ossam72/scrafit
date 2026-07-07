"""
Scrafit — Modèles Payments
Payment, Refund — Mobile Money natif africain
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
import uuid


class Payment(models.Model):
    class Method(models.TextChoices):
        ORANGE_MONEY = 'orange_money', _('Orange Money')
        MOOV_MONEY   = 'moov_money',   _('Moov Money (Flooz)')
        WAVE         = 'wave',         _('Wave')
        CASH         = 'cash',         _('Paiement à la livraison')
        CINETPAY     = 'cinetpay',     _('CinetPay (carte)')
<<<<<<< HEAD
        YENGAPAY     = 'yengapay',     _('Yenga Pay')
=======
        SCRAFITPAY   = 'scrafit_wallet', _('ScrafitPay Wallet')
>>>>>>> ea6dc6e218f5a0792c6d87a44f35bcbb2fce1f36

    class Status(models.TextChoices):
        PENDING   = 'pending',   _('En attente')
        COMPLETED = 'completed', _('Réussi')
        FAILED    = 'failed',    _('Échoué')
        CANCELLED = 'cancelled', _('Annulé')
        REFUNDED  = 'refunded',  _('Remboursé')

    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order           = models.ForeignKey('orders.Order', on_delete=models.PROTECT,
                                         related_name='payments')
    user            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    method          = models.CharField(max_length=20, choices=Method.choices)
    status          = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    amount          = models.DecimalField(max_digits=12, decimal_places=0,
                                          help_text=_('Montant en FCFA'))
    currency        = models.CharField(max_length=5, default='XOF')
    phone_number    = models.CharField(max_length=20, blank=True,
                                       help_text=_('Numéro Mobile Money utilisé'))

    # Données du provider de paiement
    provider_ref    = models.CharField(max_length=200, blank=True,
                                       help_text=_('Référence transaction côté opérateur'))
    provider_data   = models.JSONField(default=dict, blank=True,
                                       help_text=_('Réponse brute du provider'))

    initiated_at    = models.DateTimeField(auto_now_add=True)
    completed_at    = models.DateTimeField(null=True, blank=True)
    failure_reason  = models.CharField(max_length=500, blank=True)
    # Yenga Pay
    yengapay_intent_id = models.CharField(max_length=200, blank=True)
    yengapay_reference = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = _('Paiement')
        verbose_name_plural = _('Paiements')
        ordering = ['-initiated_at']

    def __str__(self):
        return f"{self.get_method_display()} — {self.amount} FCFA ({self.get_status_display()})"

    @property
    def is_successful(self):
        return self.status == self.Status.COMPLETED


class Refund(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'requested', _('Demandé')
        APPROVED  = 'approved',  _('Approuvé')
        PROCESSED = 'processed', _('Traité')
        REJECTED  = 'rejected',  _('Rejeté')

    payment     = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='refunds')
    amount      = models.DecimalField(max_digits=12, decimal_places=0)
    reason      = models.TextField()
    status      = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    admin_notes = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _('Remboursement')

    def __str__(self):
        return f"Remboursement {self.amount} FCFA — {self.payment}"


# ScrafitPay (portefeuille & séquestre) — import pour migrations Django
from .wallet_models import Escrow, Wallet, WalletTransaction  # noqa: E402,F401
