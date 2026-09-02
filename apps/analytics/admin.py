from django.contrib import admin
from .models import ActivityEvent


@admin.register(ActivityEvent)
class ActivityEventAdmin(admin.ModelAdmin):
    list_display  = ['event_type', 'user', 'session_key', 'path', 'created_at']
    list_filter   = ['event_type', 'created_at']
    search_fields = ['user__username', 'session_key', 'path']
    readonly_fields = ['user', 'session_key', 'event_type', 'path', 'metadata', 'created_at']
    date_hierarchy = 'created_at'
