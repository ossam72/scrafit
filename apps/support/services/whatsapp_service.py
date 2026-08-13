import logging
import mimetypes
import os
import uuid

import requests
import cloudinary.uploader

from io import BytesIO
from PIL import Image
from django.conf import settings
from django.db import transaction

from apps.support.models import (
    WhatsAppMessage,
    WhatsAppSession,
)

from apps.support.services.conversation_service import ConversationService
from apps.support.services.intent_service import IntentService
from apps.support.services.ai_router import AIRouter
from apps.support.services.groq_service import groq_service


logger = logging.getLogger(__name__)


MEDIA_ACK_MESSAGES = {
    "IMAGE": "📷 Merci, nous avons bien reçu votre photo. Un conseiller Polyraaga va l'examiner.",
    "VIDEO": "🎥 Merci, nous avons bien reçu votre vidéo. Un conseiller Polyraaga va l'examiner.",
    "AUDIO": "🎤 Merci, nous avons bien reçu votre message vocal. Un conseiller Polyraaga va l'écouter.",
    "DOCUMENT": "📄 Merci, nous avons bien reçu votre document. Un conseiller Polyraaga va l'examiner.",
}

MAX_AUTO_PRODUCT_PHOTOS = 3


EXTENSION_FALLBACKS = {
    "audio/ogg": ".oga",
    "audio/mpeg": ".mp3",
    "video/mp4": ".mp4",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/pdf": ".pdf",
}

WHATSAPP_SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png"}


def _prepare_whatsapp_image_file(image_field):
    """
    Ouvre l'image stockee et la convertit en JPEG si son format n'est pas
    supporte par WhatsApp Cloud API (qui n'accepte que JPEG/PNG - pas WebP).
    Retourne (fichier_pret_pour_upload, mime_type).
    """

    image_field.open()
    original_bytes = image_field.read()
    image_field.close()

    mime_type = mimetypes.guess_type(image_field.name)[0] or ""

    if mime_type in WHATSAPP_SUPPORTED_IMAGE_TYPES:
        buffer = BytesIO(original_bytes)
        buffer.name = os.path.basename(image_field.name)
        return buffer, mime_type

    img = Image.open(BytesIO(original_bytes)).convert("RGB")
    buffer = BytesIO()
    img.save(buffer, format="JPEG", quality=90)
    buffer.seek(0)
    buffer.name = "product.jpg"

    return buffer, "image/jpeg"


def guess_message_type(mime_type):
    if not mime_type:
        return "DOCUMENT"
    if mime_type.startswith("image/"):
        return "IMAGE"
    if mime_type.startswith("video/"):
        return "VIDEO"
    if mime_type.startswith("audio/"):
        return "AUDIO"
    return "DOCUMENT"


class WhatsAppService:
    def __init__(self):
        self.token = getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
        self.phone_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "")
        self.api_version = getattr(settings, "WHATSAPP_API_VERSION", "v20.0")
        self.timeout = getattr(settings, "WHATSAPP_TIMEOUT", 15)

        self.api_url = (
            f"https://graph.facebook.com/{self.api_version}/{self.phone_id}/messages"
        )

        self.media_upload_url = (
            f"https://graph.facebook.com/{self.api_version}/{self.phone_id}/media"
        )

        self.conversations = ConversationService()
        self.intent_service = IntentService()
        self.ai_router = AIRouter()

    @property
    def headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    def build_text_payload(self, phone, text):
        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "text",
            "text": {
                "preview_url": False,
                "body": text,
            },
        }

    def build_image_link_payload(self, phone, image_url, caption=""):
        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "image",
            "image": {
                "link": image_url,
                "caption": caption,
            },
        }

    def send_request(self, payload):
        try:
            response = requests.post(
                self.api_url,
                headers=self.headers,
                json=payload,
                timeout=self.timeout,
            )
            print("=== REPONSE META ===")
            print(response.status_code, response.text)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            print("=== ERREUR META ===")
            print(getattr(exc.response, "text", str(exc)))
            logger.exception("Erreur WhatsApp API : %s", exc)
            return {
                "success": False,
                "error": str(exc),
            }

    def send_text(self, phone, text):
        payload = self.build_text_payload(phone, text)
        return self.send_request(payload)

    def send_message(self, phone_number, message):
        return self.send_text(phone=phone_number, text=message)

    def get_session(self, phone, name=None):
        return self.conversations.get_or_create_session(
            phone=phone,
            client_name=name,
        )

    def get_or_create_session(self, phone_number, name=None):
        return self.get_session(phone=phone_number, name=name)

    def save_message(
        self,
        session,
        content,
        sender,
        direction,
        message_type="TEXT",
        media_url=None,
        media_mime_type=None,
        related_product_id=None,
        whatsapp_message_id=None,
    ):
        return WhatsAppMessage.objects.create(
            session=session,
            content=content or "",
            sender=sender,
            direction=direction,
            message_type=message_type,
            media_url=media_url,
            media_mime_type=media_mime_type,
            related_product_id=related_product_id,
            whatsapp_message_id=whatsapp_message_id,
        )

    def send_product_card(self, session, product):
        image = product.main_image

        if not image:
            return {
                "success": False,
                "error": "Ce produit n'a pas d'image.",
            }

        try:
            file_obj, mime_type = _prepare_whatsapp_image_file(image.image)
        except Exception:
            logger.exception("Erreur preparation image produit pour WhatsApp.")
            return {
                "success": False,
                "error": "Erreur de traitement de l'image du produit.",
            }

        media_id = self.upload_media_to_meta(file_obj, mime_type)

        if not media_id:
            return {
                "success": False,
                "error": "Echec de l'upload de l'image vers WhatsApp.",
            }

        caption_parts = [f"🛍️ {product.name}"]

        if product.is_on_sale:
            caption_parts.append(
                f"💰 {product.price} FCFA (au lieu de {product.compare_price} FCFA, -{product.discount_percent}%)"
            )
        else:
            caption_parts.append(f"💰 {product.price} FCFA")

        caption_parts.append(f"📦 Stock : {product.stock}")

        caption = "\n".join(caption_parts)

        payload = self.build_media_payload(
            phone=session.client_phone,
            media_id=media_id,
            message_type="IMAGE",
            caption=caption,
        )

        result = self.send_request(payload)

        if result.get("success") is False:
            return {
                "success": False,
                "error": result.get("error", "Erreur envoi WhatsApp."),
            }

        site_url = getattr(settings, "SITE_URL", "").rstrip("/")
        image_url = f"{site_url}{image.image.url}"

        self.save_message(
            session=session,
            content=caption,
            sender="AGENT",
            direction="OUTGOING",
            message_type="PRODUCT",
            media_url=image_url,
            media_mime_type=mime_type,
            related_product_id=product.id,
        )

        return {
            "success": True,
            "media_url": image_url,
        }

    def get_media_url_and_type(self, media_id):
        url = f"https://graph.facebook.com/{self.api_version}/{media_id}"
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            return data.get("url"), data.get("mime_type")
        except requests.RequestException:
            logger.exception(
                "Erreur recuperation info media WhatsApp (media_id=%s)", media_id
            )
            return None, None

    def _save_bytes_to_media(self, content_bytes, mime_type):
        clean_mime_type = (mime_type or "").split(";")[0].strip()

        extension = mimetypes.guess_extension(clean_mime_type) or ""

        if not extension:
            extension = EXTENSION_FALLBACKS.get(clean_mime_type, "")

        filename = f"{uuid.uuid4().hex}{extension}"

        is_audio_or_video = clean_mime_type.startswith(("audio/", "video/"))
        resource_type = "video" if is_audio_or_video else "auto"

        try:
            result = cloudinary.uploader.upload(
                content_bytes,
                folder="whatsapp",
                public_id=filename,
                resource_type=resource_type,
            )
            absolute_url = result.get("secure_url")
        except Exception:
            logger.exception("Erreur upload media WhatsApp vers Cloudinary.")
            absolute_url = None

        import tempfile

        tmp_dir = tempfile.gettempdir()
        filepath = os.path.join(tmp_dir, filename)

        with open(filepath, "wb") as f:
            f.write(content_bytes)

        return absolute_url, filepath

    def download_media(self, media_id):
        media_url, mime_type = self.get_media_url_and_type(media_id)

        if not media_url:
            return None, None, None

        try:
            response = requests.get(media_url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException:
            logger.exception(
                "Erreur telechargement media WhatsApp (media_id=%s)", media_id
            )
            return None, None, None

        absolute_url, local_path = self._save_bytes_to_media(response.content, mime_type)

        return absolute_url, mime_type, local_path

    def upload_media_to_meta(self, file_obj, mime_type):
        file_obj.seek(0)

        files = {"file": (file_obj.name, file_obj, mime_type)}
        data = {"messaging_product": "whatsapp"}
        headers = {"Authorization": f"Bearer {self.token}"}

        try:
            response = requests.post(
                self.media_upload_url,
                headers=headers,
                data=data,
                files=files,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json().get("id")
        except requests.RequestException:
            logger.exception("Erreur upload media vers Meta.")
            return None

    def build_media_payload(self, phone, media_id, message_type, caption=""):
        type_key = message_type.lower()

        media_block = {"id": media_id}

        if caption and type_key in ("image", "video", "document"):
            media_block["caption"] = caption

        return {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": type_key,
            type_key: media_block,
        }

    def send_media_message(self, session, file_obj, caption=""):
        mime_type = (
            getattr(file_obj, "content_type", None)
            or mimetypes.guess_type(file_obj.name)[0]
            or "application/octet-stream"
        )

        message_type = guess_message_type(mime_type)

        file_obj.seek(0)
        local_url, _ = self._save_bytes_to_media(file_obj.read(), mime_type)

        media_id = self.upload_media_to_meta(file_obj, mime_type)

        if not media_id:
            return {
                "success": False,
                "error": "Echec de l'upload du media vers WhatsApp.",
            }

        payload = self.build_media_payload(
            phone=session.client_phone,
            media_id=media_id,
            message_type=message_type,
            caption=caption,
        )

        result = self.send_request(payload)

        if result.get("success") is False:
            return {
                "success": False,
                "error": result.get("error", "Erreur envoi WhatsApp."),
            }

        self.save_message(
            session=session,
            content=caption,
            sender="AGENT",
            direction="OUTGOING",
            message_type=message_type,
            media_url=local_url,
            media_mime_type=mime_type,
        )

        return {
            "success": True,
            "media_url": local_url,
            "message_type": message_type,
        }

    @transaction.atomic
    def create_incoming_message(self, phone, text, name=None, whatsapp_message_id=None):
        session = self.get_session(phone=phone, name=name)

        if whatsapp_message_id:
            exists = WhatsAppMessage.objects.filter(
                whatsapp_message_id=whatsapp_message_id
            ).exists()
            if exists:
                return {"duplicate": True}

        incoming = self.conversations.register_incoming(
            session=session,
            content=text,
            whatsapp_message_id=whatsapp_message_id,
        )

        intent = self.intent_service.save_intent(session=session, message=text)

        reply = self.route_message(
            session=session,
            phone=phone,
            message=text,
            intent=intent,
        )

        return {
            "session": session,
            "incoming": incoming,
            "intent": intent,
            "response": reply,
        }

    @transaction.atomic
    def create_incoming_media_message(
        self, phone, media_id, message_type, caption=None, name=None, whatsapp_message_id=None
    ):
        session = self.get_session(phone=phone, name=name)

        if whatsapp_message_id:
            exists = WhatsAppMessage.objects.filter(
                whatsapp_message_id=whatsapp_message_id
            ).exists()
            if exists:
                return {"duplicate": True}

        media_url, mime_type, local_path = self.download_media(media_id)

        transcription = None

        if message_type == "AUDIO" and local_path:
            transcription = groq_service.transcribe_audio(local_path)

        content = caption or (transcription or "")

        self.save_message(
            session=session,
            content=content,
            sender="CUSTOMER",
            direction="INCOMING",
            message_type=message_type,
            media_url=media_url,
            media_mime_type=mime_type,
            whatsapp_message_id=whatsapp_message_id,
        )

        already_human = session.status == WhatsAppSession.Status.HUMAN_HANDLING

        if message_type == "AUDIO" and transcription and not already_human:
            intent = self.intent_service.save_intent(session=session, message=transcription)

            self.route_message(
                session=session,
                phone=phone,
                message=transcription,
                intent=intent,
            )

            return {
                "session": session,
                "media_url": media_url,
                "mime_type": mime_type,
                "transcription": transcription,
            }

        if not already_human:
            ack_text = MEDIA_ACK_MESSAGES.get(message_type, "✅ Message bien recu, merci.")

            self.save_message(
                session=session,
                content=ack_text,
                sender="AI",
                direction="OUTGOING",
                message_type="TEXT",
            )

            self.send_text(phone, ack_text)

        return {
            "session": session,
            "media_url": media_url,
            "mime_type": mime_type,
        }

    def route_message(self, session, phone, message, intent):
        if session.status == WhatsAppSession.Status.HUMAN_HANDLING:
            return None

        if hasattr(intent, "intent"):
            detected_intent = intent.intent
        elif isinstance(intent, dict):
            detected_intent = intent.get("intent")
        else:
            detected_intent = None

        response = self.ai_router.process(
            message=message,
            session=session,
            phone=phone,
            intent=detected_intent,
        )

        if isinstance(response, dict):
            text = response.get("message", "Merci pour votre message.")
            response_type = response.get("type", "AI")
            products = response.get("products", [])
        else:
            text = str(response)
            response_type = "AI"
            products = []

        self.conversations.register_ai_reply(session=session, content=text)

        self.send_text(phone, text)

        sent_photos = 0

        for product in products:
            if sent_photos >= MAX_AUTO_PRODUCT_PHOTOS:
                break
            if not getattr(product, "main_image", None):
                continue
            self.send_product_card(session=session, product=product)
            sent_photos += 1

        if response_type == "TRANSFER":
            session.status = WhatsAppSession.Status.HUMAN_HANDLING
            session.save(update_fields=["status"])

        return text


whatsapp_service = WhatsAppService()