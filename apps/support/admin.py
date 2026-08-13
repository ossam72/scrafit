from django.contrib import admin
from django.utils.html import format_html

from .models import (
    WhatsAppSession,
    WhatsAppMessage,
    AgentAssignment,
    Notification,
    ConversationAnalytics,
)


@admin.register(WhatsAppSession)
class WhatsAppSessionAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "client_name",
        "client_phone",
        "status_badge",
        "assigned_agent",
        "started_at",
        "last_message_at",
    )

    list_filter = (
        "status",
        "started_at",
    )

    search_fields = (
        "client_name",
        "client_phone",
    )

    readonly_fields = (
        "started_at",
        "last_message_at",
    )


    @admin.display(description="Statut")
    def status_badge(self, obj):

        colors = {
            "WAITING": "orange",
            "AI_HANDLING": "blue",
            "HUMAN_HANDLING": "green",
            "CLOSED": "gray",
        }

        return format_html(
            '<b style="color:{}">{}</b>',
            colors.get(obj.status, "black"),
            obj.get_status_display()
        )



@admin.register(WhatsAppMessage)
class WhatsAppMessageAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "session",
        "sender",
        "direction",
        "message_type",
        "short_content",
        "created_at",
    )

    list_filter = (
        "sender",
        "direction",
        "message_type",
    )

    search_fields = (
        "content",
        "whatsapp_message_id",
        "session__client_phone",
        "session__client_name",
    )

    readonly_fields = (
        "created_at",
    )


    @admin.display(description="Message")
    def short_content(self, obj):
        return obj.content[:60]



@admin.register(AgentAssignment)
class AgentAssignmentAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "session",
        "agent",
        "active",
        "assigned_at",
        "released_at",
    )

    list_filter = (
        "active",
        "assigned_at",
    )

    search_fields = (
        "agent__username",
        "session__client_phone",
    )



@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
        "notification_type",
        "message_preview",
        "read",
        "created_at",
    )

    list_filter = (
        "notification_type",
        "read",
    )

    search_fields = (
        "message",
        "user__username",
    )


    @admin.display(description="Message")
    def message_preview(self, obj):
        return obj.message[:60]



@admin.register(ConversationAnalytics)
class ConversationAnalyticsAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "session",
        "total_messages",
        "response_time_seconds",
        "ai_messages_count",
        "agent_messages_count",
        "generated_sale",
        "sale_amount",
        "created_at",
    )

    list_filter = (
        "generated_sale",
        "created_at",
    )

    search_fields = (
        "session__client_phone",
        "session__client_name",
    )

    readonly_fields = (
        "created_at",
    )