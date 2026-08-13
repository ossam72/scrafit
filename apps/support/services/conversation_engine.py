from apps.support.services.intent_service import IntentService
from apps.support.services.ai_router import AIRouter
from apps.support.services.customer_memory import CustomerMemory
from apps.support.services.customer_scoring import CustomerScoring

from apps.support.models import (
    WhatsAppSession,
    Notification,
)


class ConversationEngine:
    """
    Cerveau central Polyraaga.

    Coordonne :
    - IA
    - mémoire client
    - scoring
    - transfert humain
    """


    def __init__(self):

        self.intent_service = IntentService()

        self.ai_router = AIRouter()

        self.memory = CustomerMemory()

        self.scoring = CustomerScoring()



    def process(
        self,
        session,
        message
    ):


        # =========================
        # 1. Analyse intention
        # =========================

        intent = self.intent_service.save_intent(
            session,
            message
        )


        # =========================
        # 2. Mémoire client
        # =========================

        self.memory.update(
            session,
            message
        )


        # =========================
        # 3. Score client
        # =========================

        score = self.scoring.calculate(
            session
        )


        # =========================
        # 4. Décision humain / IA
        # =========================


        if (
            intent["intent"] == "HUMAN_REQUEST"
            or score >= 80
        ):


            session.status = (
                WhatsAppSession.Status.WAITING
            )

            session.save()



            Notification.objects.create(

                notification_type="NEW_CLIENT",

                message=(
                    f"Nouveau client prioritaire\n"
                    f"{session.client_phone}\n"
                    f"Score achat: {score}"
                )

            )


            return {

                "type":"HUMAN_TRANSFER",

                "message":
                "Un conseiller Polyraaga va prendre votre demande."

            }



        # =========================
        # 5. Réponse IA
        # =========================


        response = self.ai_router.process(
            message,
            session.client_phone
        )


        return response