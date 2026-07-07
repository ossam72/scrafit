"""Tests flux ScrafitPay : dépôt → séquestre → libération + QR."""

import pytest
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.payments.wallet_models import Wallet

User = get_user_model()


@pytest.fixture
def seller(db):
    return User.objects.create_user(
        username='seller_q',
        email='seller_q@test.local',
        password='pass12345!',
    )


@pytest.fixture
def buyer(db):
    return User.objects.create_user(
        username='buyer_q',
        email='buyer_q@test.local',
        password='pass12345!',
    )


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestScrafitPayFlow:
    def test_deposit_escrow_release_flow(self, api_client, buyer, seller):
        api_client.force_authenticate(user=buyer)
        r = api_client.post(
            reverse('pay_wallet_deposit'),
            {'amount': '50000', 'method': 'orange_money', 'phone': '22670001122'},
            format='json',
        )
        assert r.status_code == 200
        assert r.json()['status'] == 'success'
        assert int(r.json()['data']['new_balance']) == 50000

        r2 = api_client.post(
            reverse('pay_escrow_create'),
            {'seller_id': seller.pk, 'amount': '12000', 'reference': 'ORDER-TEST-1'},
            format='json',
        )
        assert r2.status_code == 200
        body = r2.json()['data']
        assert body['seller_id'] == seller.pk
        assert int(body['buyer_new_balance']) == 38000
        code = body['release_code']
        assert len(code) == 6 and code.isdigit()

        api_client.force_authenticate(user=seller)
        r3 = api_client.post(
            reverse('pay_escrow_release'),
            {'release_code': code},
            format='json',
        )
        assert r3.status_code == 200
        assert r3.json()['status'] == 'success'
        assert int(r3.json()['data']['amount']) == 12000

        w_seller = Wallet.objects.get(user=seller)
        assert w_seller.balance == Decimal('12000')

    def test_release_wrong_code(self, api_client, buyer, seller):
        api_client.force_authenticate(user=buyer)
        api_client.post(
            reverse('pay_wallet_deposit'),
            {'amount': '10000', 'method': 'moov_money'},
            format='json',
        )
        api_client.post(
            reverse('pay_escrow_create'),
            {'seller_id': seller.pk, 'amount': '5000'},
            format='json',
        )
        api_client.force_authenticate(user=seller)
        r = api_client.post(
            reverse('pay_escrow_release'),
            {'release_code': '000000'},
            format='json',
        )
        assert r.status_code == 400
        assert r.json()['status'] == 'error'


@pytest.mark.django_db
class TestReleaseQr:
    def test_qr_png_endpoint(self, api_client, buyer):
        api_client.force_authenticate(user=buyer)
        res = api_client.post(
            reverse('pay_escrow_release_qr'),
            {'release_code': '842917'},
            format='json',
        )
        assert res.status_code == 200
        assert res['Content-Type'] == 'image/png'
        assert res.content[:8] == b'\x89PNG\r\n\x1a\n'

    def test_qr_helper_bytes(self):
        from apps.payments.scrafit_pay.qr import release_code_to_png_bytes

        blob = release_code_to_png_bytes('123456')
        assert blob[:8] == b'\x89PNG\r\n\x1a\n'
