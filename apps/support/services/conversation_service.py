from django.utils import timezone

from django.contrib.auth import get_user_model

from apps.support.models import (
    WhatsAppSession,
    WhatsAppMessage,
)


User = get_user_model()


class ConversationService:
    """
    Gestion centrale des conversations WhatsApp Polyraaga.

    Responsable :
    - sessions clients
    - historique messages
    - IA
    - agents humains
    """


    # ==================================================
    # SESSION
    # ==================================================

    def get_or_create_session(
        self,
        phone,
        client_name=None
    ):

        session, created = (
            WhatsAppSession.objects.get_or_create(

                client_phone=phone,

                defaults={
                    "client_name": client_name,
                    "status":
                    WhatsAppSession.Status.AI_HANDLING
                }

            )
        )


        if client_name and not session.client_name:

            session.client_name = client_name
            session.save(
                update_fields=[
                    "client_name"
                ]
            )


        if not session.customer_id:

            customer = self.get_or_create_customer(
                phone=phone,
                client_name=client_name
            )

            session.customer = customer

            session.save(
                update_fields=[
                    "customer"
                ]
            )


        return session



    # ==================================================
    # COMPTE CLIENT (auto, silencieux, un par numéro)
    # ==================================================

    def get_or_create_customer(
        self,
        phone,
        client_name=None
    ):

        existing = User.objects.filter(
            phone=phone
        ).first()

        if existing:
            return existing


        base_username = f"wa_{phone}"
        username = base_username
        counter = 1

        while User.objects.filter(username=username).exists():
            username = f"{base_username}_{counter}"
            counter += 1


        customer = User(
            username=username,
            phone=phone,
            role=User.Role.BUYER,
        )


        if client_name:

            parts = client_name.strip().split(" ", 1)

            customer.first_name = parts[0]

            if len(parts) > 1:
                customer.last_name = parts[1]


        customer.set_unusable_password()

        customer.save()


        return customer

    # ==================================================
    # MESSAGE CLIENT
    # ==================================================

    def register_incoming(
        self,
        session,
        content,
        whatsapp_message_id=None
    ):


        message = WhatsAppMessage.objects.create(

            session=session,

            content=content,

            sender=
            WhatsAppMessage.Sender.CUSTOMER,

            direction=
            WhatsAppMessage.Direction.INCOMING,

            whatsapp_message_id=
            whatsapp_message_id

        )


        session.last_message_at = timezone.now()

        session.save(
            update_fields=[
                "last_message_at"
            ]
        )


        return message



    # ==================================================
    # REPONSE IA
    # ==================================================

    def register_ai_reply(
        self,
        session,
        content
    ):


        message = WhatsAppMessage.objects.create(

            session=session,

            content=content,

            sender=
            WhatsAppMessage.Sender.AI,

            direction=
            WhatsAppMessage.Direction.OUTGOING

        )


        session.status = (
            WhatsAppSession.Status.AI_HANDLING
        )


        session.last_message_at = timezone.now()


        session.save(
            update_fields=[
                "status",
                "last_message_at"
            ]
        )


        return message



    # ==================================================
    # REPONSE AGENT HUMAIN
    # ==================================================

    def register_agent_reply(
        self,
        session,
        content
    ):


        message = WhatsAppMessage.objects.create(

            session=session,

            content=content,

            sender=
            WhatsAppMessage.Sender.AGENT,

            direction=
            WhatsAppMessage.Direction.OUTGOING

        )


        session.status = (
            WhatsAppSession.Status.HUMAN_HANDLING
        )


        session.last_message_at = timezone.now()


        session.save(
            update_fields=[
                "status",
                "last_message_at"
            ]
        )


        return message



    # ==================================================
    # TRANSFERT HUMAIN
    # ==================================================

    def transfer_to_agent(
        self,
        session,
        agent=None
    ):

        session.status = (
            WhatsAppSession.Status.HUMAN_HANDLING
        )


        if agent:

            session.assigned_agent = agent


        session.save(
            update_fields=[
                "status",
                "assigned_agent"
            ]
        )


        return session



    # ==================================================
    # FERMETURE
    # ==================================================

    def close_conversation(
        self,
        session
    ):


        session.status = (
            WhatsAppSession.Status.CLOSED
        )


        session.closed_at = timezone.now()


        session.save(
            update_fields=[
                "status",
                "closed_at"
            ]
        )


        return session