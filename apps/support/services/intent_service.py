from apps.support.models import (
    MessageIntent,
    ConversationEvent,
)


class IntentService:
    """
    Intelligence comportementale Polyraaga.
    Détection automatique des intentions clients.
    """

    INTENTS = {

        "PAYMENT_REQUEST": [
            "payer",
            "paiement",
            "mobile money",
            "code de paiement",
            "code pour payer",
            "orange money",
            "moov money",
            "réglé",
            "j'ai payé",
        ],


        "PRODUCT_SEARCH": [
            "cherche",
            "recherche",
            "voir",
            "produit",
            "catalogue",
            "disponible",
            "stock",
            "avez-vous",
        ],


        "PRICE_REQUEST": [
            "prix",
            "coût",
            "combien",
            "tarif",
            "fcfa",
        ],


        "ORDER_INTENT": [
            "acheter",
            "commande",
            "commander",
            "prendre",
            "je veux",
        ],


        "DELIVERY_REQUEST": [
            "livraison",
            "envoyer",
            "transport",
            "livreur",
        ],


        "HUMAN_REQUEST": [
            "agent",
            "humain",
            "conseiller",
            "personne",
        ],
    }


    def detect(self, message):

        text = message.lower()


        for intent, keywords in self.INTENTS.items():

            for keyword in keywords:

                if keyword in text:

                    return {

                        "intent": intent,

                        "confidence": 0.90

                    }


        return {

            "intent": "UNKNOWN",

            "confidence": 0.50

        }



    def save_intent(
        self,
        session,
        message
    ):

        result = self.detect(message)



        MessageIntent.objects.create(

            session=session,

            intent=result["intent"],

            confidence=result["confidence"]

        )



        event_map = {
            
            "PAYMENT_REQUEST":
            "HUMAN_TRANSFER",

            "PRODUCT_SEARCH":
            "PRODUCT_SEARCH",


            "PRICE_REQUEST":
            "PRICE_REQUEST",


            "ORDER_INTENT":
            "ORDER_INTENT",


            "HUMAN_REQUEST":
            "HUMAN_TRANSFER",


            "DELIVERY_REQUEST":
            "MESSAGE_RECEIVED",


            "UNKNOWN":
            "MESSAGE_RECEIVED",

        }



        ConversationEvent.objects.create(

            session=session,

            event_type=event_map.get(
                result["intent"],
                "MESSAGE_RECEIVED"
            ),


            metadata={

                "message": message,

                "intent": result["intent"],

                "confidence": result["confidence"]

            }

        )


        return result