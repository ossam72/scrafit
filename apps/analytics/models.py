from django.db import models
from django.conf import settings


class ActivityEvent(models.Model):
    class EventType(models.TextChoices):
        PAGE_VIEW = 'page_view', 'Page vue'
        PRODUCT_VIEW = 'product_view', 'Produit consulté'
        ADD_TO_CART = 'add_to_cart', 'Ajout panier'
        SEARCH = 'search', 'Recherche'
        SIGNUP = 'signup', 'Inscription'
        PURCHASE = 'purchase', 'Achat'
        LOGIN = 'login', 'Connexion'

    user        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity_events')
    session_key = models.CharField(max_length=40, db_index=True, blank=True)
    event_type  = models.CharField(max_length=20, choices=EventType.choices, db_index=True)
    path        = models.CharField(max_length=500, blank=True)
    metadata    = models.JSONField(default=dict, blank=True)
    created_at  = models.DateTimeField(db_index=True, auto_now_add=True)

    class Meta:
        verbose_name = 'Événement d\'activité'
        verbose_name_plural = 'Événements d\'activité'
        indexes = [
            models.Index(fields=['event_type', 'created_at']),
            models.Index(fields=['user', 'created_at']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        who = self.user or self.session_key or 'anonyme'
        return f'{self.event_type} — {who} — {self.created_at:%Y-%m-%d %H:%M}'