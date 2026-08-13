from django.utils import timezone

from apps.support.models import (
    AgentAssignment,
    Notification,
    WhatsAppSession,
)


class AgentService:
    """
    Gestion des conseillers Polyraaga.
    """

    def assign(
        self,
        session,
        agent,
    ):
        """
        Un agent prend la conversation.
        """

        AgentAssignment.objects.filter(
            session=session,
            active=True,
        ).update(
            active=False,
            released_at=timezone.now(),
        )

        assignment = AgentAssignment.objects.create(
            session=session,
            agent=agent,
            active=True,
        )

        session.assigned_agent = agent
        session.status = WhatsAppSession.Status.HUMAN_HANDLING

        session.save(
            update_fields=[
                "assigned_agent",
                "status",
            ]
        )

        return assignment

    def release(
        self,
        session,
    ):
        """
        L'agent rend la conversation à l'IA.
        """

        AgentAssignment.objects.filter(
            session=session,
            active=True,
        ).update(
            active=False,
            released_at=timezone.now(),
        )

        session.assigned_agent = None
        session.status = WhatsAppSession.Status.AI_HANDLING

        session.save(
            update_fields=[
                "assigned_agent",
                "status",
            ]
        )

        return session

    def notify_agents(
        self,
        message,
    ):
        """
        Notification envoyée à tous les conseillers.
        """

        agents = (
            AgentAssignment.objects
            .values_list(
                "agent",
                flat=True,
            )
            .distinct()
        )

        notifications = []

        for agent_id in agents:

            notifications.append(

                Notification(

                    user_id=agent_id,

                    notification_type=(
                        Notification.NotificationType.NEW_MESSAGE
                    ),

                    message=message,

                )

            )

        Notification.objects.bulk_create(
            notifications,
            ignore_conflicts=True,
        )