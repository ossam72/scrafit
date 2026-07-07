"""Routes ScrafitPay — préfixe /api/pay/."""

from django.urls import path

from apps.payments import views_scrafitpay as v

urlpatterns = [
    path('wallet/balance/', v.WalletBalanceView.as_view(), name='pay_wallet_balance'),
    path('wallet/deposit/', v.WalletDepositView.as_view(), name='pay_wallet_deposit'),
    path('wallet/withdraw/', v.WalletWithdrawView.as_view(), name='pay_wallet_withdraw'),
    path('escrow/create/', v.EscrowCreateView.as_view(), name='pay_escrow_create'),
    path('escrow/release/', v.EscrowReleaseView.as_view(), name='pay_escrow_release'),
    path('escrow/release-code/qr/', v.EscrowReleaseQrView.as_view(), name='pay_escrow_release_qr'),
    path('escrow/refund/', v.EscrowRefundView.as_view(), name='pay_escrow_refund'),
]
