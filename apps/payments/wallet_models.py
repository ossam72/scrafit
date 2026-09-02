"""
ScrafitPay — portefeuille, mouvements et séquestre (Mobile Money + escrow).
"""

import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

class Wallet(models.Model):
    """Portefeuille électronique (1 par utilisateur)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='scrafit_wallet',
    )
    balance = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        default=0,
        validators=[MinValueValidator(0)],
        help_text=_('Solde en unité monétaire (ex. FCFA)'),
    )
    currency = models.CharField(max_length=5, default='XOF')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Portefeuille ScrafitPay')
        verbose_name_plural = _('Portefeuilles ScrafitPay')

    def __str__(self):
        return f'{self.user} — {self.balance} {self.currency}'

class WalletTransaction(models.Model):
    """Trace tout mouvement (dépôt, retrait, séquestre, etc.)."""

    class Status(models.TextChoices):
        PENDING = 'pending', _('En attente')
        COMPLETED = 'completed', _('Terminé')
        ESCROW = 'escrow', _('En séquestre')
        FAILED = 'failed', _('Échoué')
        REFUNDED = 'refunded', _('Remboursé')

    class Kind(models.TextChoices):
        DEPOSIT = 'deposit', _('Dépôt')
        WITHDRAW = 'withdraw', _('Retrait')
        ESCROW_HOLD = 'escrow_hold', _('Blocage séquestre')
        ESCROW_RELEASE = 'escrow_release', _('Libération vers vendeur')
        ESCROW_REFUND = 'escrow_refund', _('Remboursement acheteur')
        SUPPORT = 'support', _('Soutien étudiant')
        RESELLER_MARGIN = 'reseller_margin', _('Marge revendeur')

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='pay_tx_sent',
        null=True,
        blank=True,
        help_text=_('Émetteur (vide si crédit système / opérateur)'),
    )
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='pay_tx_received',
        null=True,
        blank=True,
        help_text=_('Bénéficiaire'),
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(0)],
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    kind = models.CharField(max_length=30, choices=Kind.choices)
    reference = models.CharField(
        max_length=120,
        blank=True,
        db_index=True,
        help_text=_('Référence métier / fournisseur / idempotence'),
    )
    notes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Transaction ScrafitPay')
        verbose_name_plural = _('Transactions ScrafitPay')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['reference']),
        ]

    def __str__(self):
        return f'{self.kind} {self.amount} ({self.status})'

class Escrow(models.Model):
    """Fonds bloqués jusqu'à livraison (code de libération) ou remboursement."""

    class Status(models.TextChoices):
        PENDING = 'pending', _('En attente')
        RELEASED = 'released', _('Libéré au vendeur')
        REFUNDED = 'refunded', _('Remboursé à l\'acheteur')

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='escrows_as_buyer',
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='escrows_as_seller',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=0, validators=[MinValueValidator(1)])
    currency = models.CharField(max_length=5, default='XOF')

    lock_transaction = models.OneToOneField(
        WalletTransaction,
        on_delete=models.PROTECT,
        related_name='escrow_lock',
        help_text=_('Écriture qui bloque le solde acheteur'),
    )
    release_code_hash = models.CharField(max_length=128)
    is_delivered = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Séquestre ScrafitPay')
        verbose_name_plural = _('Séquestres ScrafitPay')
        ordering = ['-created_at']

    def __str__(self):
        return f'Escrow {self.amount} {self.currency} — {self.buyer} → {self.seller} ({self.status})'