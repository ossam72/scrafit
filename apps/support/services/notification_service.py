from django.contrib.auth import get_user_model
from django.db import transaction

from apps.support.models import Notification


User = get_user_model()


class NotificationService:
    """
    Gestion centralisée des notifications.

    Toutes les notifications de Scrafit passent ici.

    Plus tard :
    - WebSocket
    - Redis Pub/Sub
    - Firebase
    - Push mobile
    """

    def create(
        self,
        user,
        notification_type,
        message,
    ):

        return Notification.objects.create(
            user=user,
            notification_type=notification_type,
            message=message,
        )

    @transaction.atomic
    def notify_all_agents(
        self,
        notification_type,
        message,
    ):

        agents = User.objects.filter(
            is_active=True,
        )

        notifications = [

            Notification(
                user=agent,
                notification_type=notification_type,
                message=message,
            )

            for agent in agents

        ]

        Notification.objects.bulk_create(
            notifications,
            batch_size=500,
        )

        return len(notifications)

    def notify_new_customer(
        self,
        session,
    ):

        return self.notify_all_agents(
            Notification.NotificationType.NEW_CLIENT,
            (
                f"Nouveau client : "
                f"{session.client_phone}"
            ),
        )

    def notify_new_message(
        self,
        session,
    ):

        return self.notify_all_agents(
            Notification.NotificationType.NEW_MESSAGE,
            (
                f"Nouveau message de "
                f"{session.client_phone}"
            ),
        )

    def notify_transfer(
        self,
        session,
    ):

        return self.notify_all_agents(
            Notification.NotificationType.TRANSFER,
            (
                f"Transfert humain demandé : "
                f"{session.client_phone}"
            ),
        )

    def notify_sale(
        self,
        session,
        amount,
    ):

        return self.notify_all_agents(
            Notification.NotificationType.SALE,
            (
                f"Vente réalisée : "
                f"{amount} FCFA - "
                f"{session.client_phone}"
            ),
        )

    def unread_count(
        self,
        user,
    ):

        return Notification.objects.filter(
            user=user,
            read=False,
        ).count()

    def mark_as_read(
        self,
        notification,
    ):

        notification.read = True

        notification.save(
            update_fields=[
                "read",
            ]
        )

        return notification

    def mark_all_as_read(
        self,
        user,
    ):

        return Notification.objects.filter(
            user=user,
            read=False,
        ).update(
            read=True,
        )