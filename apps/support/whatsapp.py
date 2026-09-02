import requests

from django.conf import settings


class WhatsAppClient:
    """
    Client WhatsApp Cloud API Meta
    """

    def __init__(self):

        self.token = settings.WHATSAPP_ACCESS_TOKEN

        self.phone_number_id = (
            settings.WHATSAPP_PHONE_NUMBER_ID
        )

        self.url = (
            f"https://graph.facebook.com/v20.0/"
            f"{self.phone_number_id}/messages"
        )


    def send_message(self, phone, message):

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }


        payload = {

            "messaging_product": "whatsapp",

            "to": phone,

            "type": "text",

            "text": {
                "body": message
            }
        }


        response = requests.post(
            self.url,
            headers=headers,
            json=payload
        )


        return response.json()