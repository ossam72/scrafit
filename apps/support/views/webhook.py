import json
import logging

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from apps.support.services.whatsapp_service import whatsapp_service

logger = logging.getLogger(__name__)


MEDIA_TYPES = {"image", "video", "audio", "document"}


def process_payload(payload):
    """
    Traite le payload envoyé par Meta Cloud API.
    Gère les messages entrants (texte, médias) et les statuts
    de livraison des messages sortants (sent/delivered/read/failed).
    """

    entries = payload.get("entry", [])

    for entry in entries:

        changes = entry.get("changes", [])

        for change in changes:

            value = change.get("value", {})

            contacts = value.get("contacts", [])
            messages = value.get("messages", [])
            statuses = value.get("statuses", [])

            customer_name = None

            if contacts:
                customer_name = (
                    contacts[0]
                    .get("profile", {})
                    .get("name")
                )

            for message in messages:

                msg_type = message.get("type")

                if msg_type == "text":

                    whatsapp_service.create_incoming_message(
                        phone=message.get("from"),
                        text=message.get("text", {}).get("body", ""),
                        name=customer_name,
                        whatsapp_message_id=message.get("id"),
                    )

                    continue

                if msg_type in MEDIA_TYPES:

                    media_block = message.get(msg_type, {})

                    media_id = media_block.get("id")

                    if not media_id:
                        continue

                    caption = media_block.get("caption", "")

                    whatsapp_service.create_incoming_media_message(
                        phone=message.get("from"),
                        media_id=media_id,
                        message_type=msg_type.upper(),
                        caption=caption,
                        name=customer_name,
                        whatsapp_message_id=message.get("id"),
                    )

                    continue

                logger.info(
                    "Type de message WhatsApp non géré : %s — payload complet : %s",
                    msg_type,
                    json.dumps(message)
                )

            # ── Statuts de livraison (sent / delivered / read / failed) ──
            for status_entry in statuses:

                status_value = status_entry.get("status")
                message_id = status_entry.get("id")
                errors = status_entry.get("errors", [])

                if status_value == "failed":

                    error_details = "; ".join(
                        f"{e.get('code')}: {e.get('title')} — {e.get('message', '')}"
                        for e in errors
                    )

                    logger.error(
                        "Échec livraison WhatsApp (message_id=%s) : %s",
                        message_id,
                        error_details or "raison inconnue"
                    )

                else:

                    logger.info(
                        "Statut WhatsApp (message_id=%s) : %s",
                        message_id,
                        status_value
                    )

@csrf_exempt
def whatsapp_webhook(request):
    """
    Webhook officiel Meta WhatsApp Cloud API.
    """

    # Vérification Meta
    if request.method == "GET":

        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if (
            mode == "subscribe"
            and token == settings.WHATSAPP_VERIFY_TOKEN
        ):
            logger.info("Webhook Meta vérifié.")
            return HttpResponse(challenge)

        logger.warning("Échec de vérification du webhook.")
        return HttpResponse(status=403)

    # Réception des événements
    if request.method == "POST":

        try:
            payload = json.loads(request.body)

        except json.JSONDecodeError:

            logger.exception("JSON invalide reçu de Meta.")

            return JsonResponse(
                {
                    "success": False,
                    "error": "Invalid JSON",
                },
                status=400,
            )

        try:

            process_payload(payload)

        except Exception:

            logger.exception("Erreur pendant le traitement du webhook.")

            return JsonResponse(
                {
                    "success": False,
                    "error": "Processing error",
                },
                status=500,
            )

        return JsonResponse(
            {
                "success": True,
            }
        )

    return HttpResponse(status=405)