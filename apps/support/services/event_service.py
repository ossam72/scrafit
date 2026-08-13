from apps.support.models import ConversationEvent



class EventService:
    """
    Gestion des événements utilisateurs Polyraaga.
    """


    def create(
        self,
        session,
        event_type,
        metadata=None
    ):

        event = ConversationEvent.objects.create(
            session=session,
            event_type=event_type,
            metadata=metadata or {}
        )


        return event