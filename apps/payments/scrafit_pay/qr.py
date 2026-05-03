"""Génération d’images PNG QR (libération séquestre, profonde copies, etc.)."""

from __future__ import annotations

import io

import qrcode
from qrcode.constants import ERROR_CORRECT_M


def release_code_to_png_bytes(text: str, box_size: int = 8, border: int = 2) -> bytes:
    """
    Encode la chaîne (ex. code 6 chiffres) en PNG pour affichage acheteur → vendeur.
    """
    cleaned = (text or '').strip()
    if not cleaned:
        raise ValueError('Contenu vide')

    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(cleaned)
    qr.make(fit=True)
    img = qr.make_image(fill_color='#131921', back_color='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()
