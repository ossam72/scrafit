"""
ScrafitPay — logique métier : atomicité, select_for_update, simulation Mobile Money.
"""

from __future__ import annotations

import random
import secrets
import string
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.payments.wallet_models import Escrow, Wallet, WalletTransaction

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser

User = get_user_model()


class ScrafitPayError(Exception):
    """Erreur métier prévisible."""

    def __init__(self, message: str, code: str = 'pay_error'):
        self.message = message
        self.code = code
        super().__init__(message)


def get_or_create_wallet(user: AbstractUser) -> Wallet:
    w, _ = Wallet.objects.get_or_create(user=user, defaults={'currency': 'XOF'})
    return w


def _generate_release_code() -> str:
    """Code à 6 chiffres."""
    return ''.join(random.choices(string.digits, k=6))


def simulate_mobile_money_deposit(
    *,
    user: AbstractUser,
    amount: Decimal,
    method: str,
    phone: str = '',
) -> dict[str, Any]:
    """
    Simulation dépôt Orange Money / Moov / Wave — crédite immédiatement le wallet.
    Brancher FedaPay / API opérateur plus tard via reference / webhook.
    """
    if amount <= 0:
        raise ScrafitPayError('Le montant doit être positif.', 'invalid_amount')

    ref = f'SIM-{timezone.now().strftime("%Y%m%d%H%M%S")}-{secrets.token_hex(4)}'

    with db_transaction.atomic():
        wallet = Wallet.objects.select_for_update().get(pk=get_or_create_wallet(user).pk)
        wallet.balance += amount
        wallet.full_clean()
        wallet.save(update_fields=['balance', 'updated_at'])

        wt = WalletTransaction.objects.create(
            sender=None,
            receiver=user,
            amount=amount,
            status=WalletTransaction.Status.COMPLETED,
            kind=WalletTransaction.Kind.DEPOSIT,
            reference=ref,
            notes={
                'simulated': True,
                'method': method,
                'phone': phone,
                'provider_message': 'Simulation ScrafitPay — brancher API réelle plus tard.',
            },
        )

    return {
        'transaction_id': str(wt.id),
        'reference': ref,
        'amount': str(amount),
        'currency': wallet.currency,
        'new_balance': str(wallet.balance),
        'simulated': True,
    }


def withdraw_to_mobile_money(
    *,
    user: AbstractUser,
    amount: Decimal,
    phone: str,
) -> dict[str, Any]:
    """Retrait vers numéro Mobile Money — simulation sortante."""
    if amount <= 0:
        raise ScrafitPayError('Le montant doit être positif.', 'invalid_amount')
    if not phone or len(phone) < 8:
        raise ScrafitPayError('Numéro de téléphone invalide.', 'invalid_phone')

    ref = f'WD-{timezone.now().strftime("%Y%m%d%H%M%S")}-{secrets.token_hex(4)}'

    with db_transaction.atomic():
        wallet = Wallet.objects.select_for_update().get(pk=get_or_create_wallet(user).pk)
        if wallet.balance < amount:
            raise ScrafitPayError('Solde insuffisant.', 'insufficient_funds')

        wallet.balance -= amount
        wallet.full_clean()
        wallet.save(update_fields=['balance', 'updated_at'])

        wt = WalletTransaction.objects.create(
            sender=user,
            receiver=None,
            amount=amount,
            status=WalletTransaction.Status.COMPLETED,
            kind=WalletTransaction.Kind.WITHDRAW,
            reference=ref,
            notes={
                'simulated': True,
                'destination_phone': phone,
                'provider_message': 'Simulation — API Mobile Money à brancher.',
            },
        )

    return {
        'transaction_id': str(wt.id),
        'reference': ref,
        'amount': str(amount),
        'currency': wallet.currency,
        'new_balance': str(wallet.balance),
        'simulated': True,
    }


def create_escrow_hold(
    *,
    buyer: AbstractUser,
    seller_id: int,
    amount: Decimal,
    external_reference: str = '',
) -> dict[str, Any]:
    """
    Bloque `amount` sur le wallet acheteur ; crée Escrow + code de libération (hashé).
    """
    if amount <= 0:
        raise ScrafitPayError('Le montant doit être positif.', 'invalid_amount')
    if seller_id == buyer.pk:
        raise ScrafitPayError('Le vendeur doit être différent de l’acheteur.', 'invalid_seller')

    seller = User.objects.filter(pk=seller_id).first()
    if not seller:
        raise ScrafitPayError('Vendeur introuvable.', 'seller_not_found')

    release_plain = _generate_release_code()
    release_hash = make_password(release_plain)

    with db_transaction.atomic():
        buyer_wallet = Wallet.objects.select_for_update().get(pk=get_or_create_wallet(buyer).pk)
        if buyer_wallet.balance < amount:
            raise ScrafitPayError('Solde insuffisant pour le séquestre.', 'insufficient_funds')

        buyer_wallet.balance -= amount
        buyer_wallet.full_clean()
        buyer_wallet.save(update_fields=['balance', 'updated_at'])

        lock_tx = WalletTransaction.objects.create(
            sender=buyer,
            receiver=seller,
            amount=amount,
            status=WalletTransaction.Status.ESCROW,
            kind=WalletTransaction.Kind.ESCROW_HOLD,
            reference=external_reference or f'ESCROW-{secrets.token_hex(8)}',
            notes={'seller_id': seller_id},
        )

        esc = Escrow.objects.create(
            buyer=buyer,
            seller=seller,
            amount=amount,
            currency=buyer_wallet.currency,
            lock_transaction=lock_tx,
            release_code_hash=release_hash,
            status=Escrow.Status.PENDING,
        )

    return {
        'transaction_id': str(lock_tx.id),
        'escrow_id': str(esc.id),
        'release_code': release_plain,
        'amount': str(amount),
        'currency': buyer_wallet.currency,
        'buyer_new_balance': str(buyer_wallet.balance),
        'seller_id': seller_id,
    }


def release_escrow_by_code(
    *,
    seller: AbstractUser,
    release_code: str,
    escrow_id: UUID | None = None,
) -> dict[str, Any]:
    """Le vendeur soumet le code fourni par l’acheteur à la livraison."""
    code = (release_code or '').strip()
    if len(code) != 6 or not code.isdigit():
        raise ScrafitPayError('Code de libération invalide (6 chiffres attendus).', 'invalid_code')

    with db_transaction.atomic():
        qs = Escrow.objects.select_for_update().filter(
            seller=seller,
            status=Escrow.Status.PENDING,
        )
        if escrow_id is not None:
            qs = qs.filter(id=escrow_id)
        qs = qs.select_related('buyer', 'seller', 'lock_transaction')
        matched = None
        for esc in qs:
            if check_password(code, esc.release_code_hash):
                matched = esc
                break

        if not matched:
            raise ScrafitPayError('Code incorrect ou séquestre déjà traité.', 'release_failed')

        seller_wallet = Wallet.objects.select_for_update().get(pk=get_or_create_wallet(seller).pk)
        seller_wallet.balance += matched.amount
        seller_wallet.full_clean()
        seller_wallet.save(update_fields=['balance', 'updated_at'])

        payout = WalletTransaction.objects.create(
            sender=matched.buyer,
            receiver=seller,
            amount=matched.amount,
            status=WalletTransaction.Status.COMPLETED,
            kind=WalletTransaction.Kind.ESCROW_RELEASE,
            reference=f'RELEASE-{matched.id}',
            notes={'escrow_id': str(matched.id)},
        )

        matched.status = Escrow.Status.RELEASED
        matched.is_delivered = True
        matched.save(update_fields=['status', 'is_delivered', 'updated_at'])

        WalletTransaction.objects.filter(pk=matched.lock_transaction_id).update(
            status=WalletTransaction.Status.COMPLETED
        )

    return {
        'escrow_id': str(matched.id),
        'payout_transaction_id': str(payout.id),
        'amount': str(matched.amount),
        'seller_new_balance': str(seller_wallet.balance),
    }


def refund_escrow(*, buyer: AbstractUser, escrow_id: str) -> dict[str, Any]:
    """Rembourse l’acheteur si le séquestre est encore en attente (litige / non-expédition)."""
    with db_transaction.atomic():
        esc = Escrow.objects.select_for_update().filter(id=escrow_id).select_related('buyer').first()
        if not esc:
            raise ScrafitPayError('Séquestre introuvable.', 'not_found')
        if esc.buyer_id != buyer.pk:
            raise ScrafitPayError('Non autorisé.', 'forbidden')
        if esc.status != Escrow.Status.PENDING:
            raise ScrafitPayError('Ce séquestre ne peut plus être remboursé.', 'invalid_state')

        buyer_wallet = Wallet.objects.select_for_update().get(pk=get_or_create_wallet(buyer).pk)
        buyer_wallet.balance += esc.amount
        buyer_wallet.full_clean()
        buyer_wallet.save(update_fields=['balance', 'updated_at'])

        refund_tx = WalletTransaction.objects.create(
            sender=None,
            receiver=buyer,
            amount=esc.amount,
            status=WalletTransaction.Status.REFUNDED,
            kind=WalletTransaction.Kind.ESCROW_REFUND,
            reference=f'REFUND-{esc.id}',
            notes={'escrow_id': str(esc.id)},
        )

        esc.status = Escrow.Status.REFUNDED
        esc.save(update_fields=['status', 'updated_at'])

        lock_tx = esc.lock_transaction
        WalletTransaction.objects.filter(pk=lock_tx.pk).update(status=WalletTransaction.Status.REFUNDED)

    return {
        'escrow_id': str(esc.id),
        'refund_transaction_id': str(refund_tx.id),
        'amount': str(esc.amount),
        'buyer_new_balance': str(buyer_wallet.balance),
    }
