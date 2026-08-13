from apps.support.models import (
    ConversationAnalytics,
    ConversationEvent
)


class AnalyticsService:
    """
    Analyse comportement client Polyraaga
    """

    def create_event(
        self,
        session,
        event_type,
        metadata=None
    ):

        return ConversationEvent.objects.create(
            session=session,
            event_type=event_type,
            metadata=metadata or {}
        )



    def update_analytics(
        self,
        session,
        intent=None
    ):

        analytics, created = ConversationAnalytics.objects.get_or_create(
            session=session
        )


        analytics.total_messages += 1


        if intent:
            analytics.main_intent = intent


        analytics.save()


        return analytics