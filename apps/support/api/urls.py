from django.urls import path

from .views import (
    SessionListAPIView,
    MessageDetailAPIView,
    AssignAgentAPIView,
    WhatsAppWebhookAPIView,
    SendAgentMessageAPIView,
    SendAgentMediaAPIView,
    SendProductCardAPIView,
    CreateOrderFromChatAPIView,
)
from .chat_views import ChatAPIView


urlpatterns = [

    path("sessions/", SessionListAPIView.as_view(), name="sessions"),
    path("messages/<int:pk>/", MessageDetailAPIView.as_view(), name="messages"),
    path("assign/", AssignAgentAPIView.as_view(), name="assign-agent"),
    path("webhook/", WhatsAppWebhookAPIView.as_view(), name="whatsapp-webhook"),
    path("chat/", ChatAPIView.as_view(), name="chat"),
    path("send-message/", SendAgentMessageAPIView.as_view(), name="send-agent-message"),
    path("send-media/", SendAgentMediaAPIView.as_view(), name="send-agent-media"),
    path("send-product/", SendProductCardAPIView.as_view(), name="send-product-card"),
    path("create-order/", CreateOrderFromChatAPIView.as_view(), name="create-order"),

]