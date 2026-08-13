from rest_framework import serializers

from apps.support.models import (
    WhatsAppSession,
    WhatsAppMessage,
    AgentAssignment
)



class WhatsAppMessageSerializer(serializers.ModelSerializer):

    class Meta:
        model = WhatsAppMessage
        fields = "__all__"



class WhatsAppSessionSerializer(serializers.ModelSerializer):

    messages = WhatsAppMessageSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = WhatsAppSession
        fields = [
            "id",
            "client_phone",
            "client_name",
            "customer",
            "status",
            "assigned_agent",
            "started_at",
            "last_message_at",
            "messages",
        ]



class AssignAgentSerializer(serializers.Serializer):

    session_id = serializers.IntegerField()

    agent_id = serializers.IntegerField()