"""
API REST ScrafitPay — JWT obligatoire, réponses JSON normalisées.
"""

from decimal import Decimal

from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.payments.scrafit_pay.qr import release_code_to_png_bytes
from apps.payments.scrafit_pay.services import (
    ScrafitPayError,
    create_escrow_hold,
    get_or_create_wallet,
    refund_escrow,
    release_escrow_by_code,
    simulate_mobile_money_deposit,
    withdraw_to_mobile_money,
)
from apps.payments.serializers_scrafitpay import (
    DepositSerializer,
    EscrowCreateSerializer,
    EscrowRefundSerializer,
    EscrowReleaseSerializer,
    ReleaseQrSerializer,
    WithdrawSerializer,
)


def _success(data: dict) -> Response:
    return Response({'status': 'success', 'data': data})


def _error(message: str, code: str = 'error', status: int = 400, errors=None) -> Response:
    payload = {'status': 'error', 'message': message, 'code': code}
    if errors is not None:
        payload['errors'] = errors
    return Response(payload, status=status)


class ScrafitPayMixin:
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]


class WalletBalanceView(ScrafitPayMixin, APIView):
    """GET /api/pay/wallet/balance/"""

    def get(self, request):
        wallet = get_or_create_wallet(request.user)
        return _success(
            {
                'balance': str(wallet.balance),
                'currency': wallet.currency,
                'user_id': request.user.pk,
            }
        )


class WalletDepositView(ScrafitPayMixin, APIView):
    """POST /api/pay/wallet/deposit/ — simulation Mobile Money."""

    def post(self, request):
        ser = DepositSerializer(data=request.data)
        if not ser.is_valid():
            return _error('Validation impossible.', 'validation_error', errors=ser.errors)
        try:
            data = simulate_mobile_money_deposit(
                user=request.user,
                amount=Decimal(str(ser.validated_data['amount'])),
                method=ser.validated_data['method'],
                phone=ser.validated_data.get('phone') or '',
            )
            return _success(data)
        except ScrafitPayError as e:
            return _error(e.message, e.code)


class WalletWithdrawView(ScrafitPayMixin, APIView):
    """POST /api/pay/wallet/withdraw/"""

    def post(self, request):
        ser = WithdrawSerializer(data=request.data)
        if not ser.is_valid():
            return _error('Validation impossible.', 'validation_error', errors=ser.errors)
        try:
            data = withdraw_to_mobile_money(
                user=request.user,
                amount=Decimal(str(ser.validated_data['amount'])),
                phone=ser.validated_data['phone'].strip(),
            )
            return _success(data)
        except ScrafitPayError as e:
            return _error(e.message, e.code)


class EscrowCreateView(ScrafitPayMixin, APIView):
    """POST /api/pay/escrow/create/"""

    def post(self, request):
        ser = EscrowCreateSerializer(data=request.data)
        if not ser.is_valid():
            return _error('Validation impossible.', 'validation_error', errors=ser.errors)
        try:
            data = create_escrow_hold(
                buyer=request.user,
                seller_id=ser.validated_data['seller_id'],
                amount=Decimal(str(ser.validated_data['amount'])),
                external_reference=ser.validated_data.get('reference') or '',
            )
            return _success(data)
        except ScrafitPayError as e:
            return _error(e.message, e.code)


class EscrowReleaseView(ScrafitPayMixin, APIView):
    """POST /api/pay/escrow/release/ — vendeur soumet le code."""

    def post(self, request):
        ser = EscrowReleaseSerializer(data=request.data)
        if not ser.is_valid():
            return _error('Validation impossible.', 'validation_error', errors=ser.errors)
        try:
            data = release_escrow_by_code(
                seller=request.user,
                release_code=ser.validated_data['release_code'],
                escrow_id=ser.validated_data.get('escrow_id'),
            )
            return _success(data)
        except ScrafitPayError as e:
            return _error(e.message, e.code)


class EscrowRefundView(ScrafitPayMixin, APIView):
    """POST /api/pay/escrow/refund/ — acheteur récupère les fonds."""

    def post(self, request):
        ser = EscrowRefundSerializer(data=request.data)
        if not ser.is_valid():
            return _error('Validation impossible.', 'validation_error', errors=ser.errors)
        try:
            data = refund_escrow(
                buyer=request.user,
                escrow_id=str(ser.validated_data['escrow_id']),
            )
            return _success(data)
        except ScrafitPayError as e:
            return _error(e.message, e.code)


class EscrowReleaseQrView(ScrafitPayMixin, APIView):
    """
    POST /api/pay/escrow/release-code/qr/
    Corps : {"release_code": "123456"} — réponse image/png (QR).
    """

    def post(self, request):
        ser = ReleaseQrSerializer(data=request.data)
        if not ser.is_valid():
            return _error('Validation impossible.', 'validation_error', errors=ser.errors)
        try:
            png = release_code_to_png_bytes(ser.validated_data['release_code'])
        except ValueError as e:
            return _error(str(e), 'invalid_code', status=400)
        res = HttpResponse(png, content_type='image/png')
        res['Content-Disposition'] = 'inline; filename="scrafitpay-release-code.png"'
        res['Cache-Control'] = 'no-store'
        return res
