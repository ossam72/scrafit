from django.db import models
from django.conf import settings



class WhatsAppSession(models.Model):
    """
    Conversation complète client WhatsApp
    """

    class Status(models.TextChoices):
        WAITING = "WAITING", "En attente"
        AI_HANDLING = "AI_HANDLING", "Gérée par IA"
        HUMAN_HANDLING = "HUMAN_HANDLING", "Gérée par humain"
        CLOSED = "CLOSED", "Fermée"


    client_phone = models.CharField(
        max_length=20,
        db_index=True
    )


    client_name = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )


    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="whatsapp_sessions"
    )


    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True
    )


    assigned_agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="support_sessions"
    )


    started_at = models.DateTimeField(
        auto_now_add=True
    )


    closed_at = models.DateTimeField(
        null=True,
        blank=True
    )


    last_message_at = models.DateTimeField(
        auto_now=True,
        db_index=True
    )


    pending_order = models.JSONField(
        default=dict,
        blank=True,
        help_text="Infos de commande en cours de collecte (nom, téléphone, adresse, produit) avant création réelle."
    )

    class Meta:
        ordering = [
            "-last_message_at"
        ]


    def __str__(self):
        return f"{self.client_name or 'Client'} - {self.client_phone}"
class WhatsAppMessage(models.Model):
    """
    Historique messages WhatsApp
    """


    class Direction(models.TextChoices):
        INCOMING = "INCOMING", "Reçu"
        OUTGOING = "OUTGOING", "Envoyé"



    class Sender(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Client"
        AI = "AI", "IA"
        AGENT = "AGENT", "Agent"



    class MessageType(models.TextChoices):
        TEXT = "TEXT", "Texte"
        IMAGE = "IMAGE", "Image"
        VIDEO = "VIDEO", "Vidéo"
        AUDIO = "AUDIO", "Audio / Vocal"
        DOCUMENT = "DOCUMENT", "Document"
        PRODUCT = "PRODUCT", "Fiche produit"



    session = models.ForeignKey(
        WhatsAppSession,
        on_delete=models.CASCADE,
        related_name="messages"
    )


    direction = models.CharField(
        max_length=20,
        choices=Direction.choices,
        db_index=True
    )


    sender = models.CharField(
        max_length=20,
        choices=Sender.choices,
        db_index=True
    )


    message_type = models.CharField(
        max_length=20,
        choices=MessageType.choices,
        default=MessageType.TEXT
    )


    content = models.TextField(
        blank=True
    )


    media_url = models.URLField(
        max_length=500,
        blank=True,
        null=True
    )


    media_mime_type = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )


    related_product_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True
    )


    whatsapp_message_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        unique=True
    )


    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )


    class Meta:
        ordering = [
            "created_at"
        ]



    def __str__(self):
        return f"{self.sender}: {self.content[:50]}"







class AgentAssignment(models.Model):
    """
    Historique attribution agents
    """


    session = models.ForeignKey(
        WhatsAppSession,
        on_delete=models.CASCADE,
        related_name="assignments"
    )


    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="agent_assignments"
    )


    active = models.BooleanField(
        default=True
    )


    assigned_at = models.DateTimeField(
        auto_now_add=True
    )


    released_at = models.DateTimeField(
        null=True,
        blank=True
    )


    class Meta:
        ordering = [
            "-assigned_at"
        ]



    def __str__(self):
        return f"{self.agent} -> {self.session.client_phone}"








class Notification(models.Model):
    """
    Notifications dashboard temps réel
    """


    class NotificationType(models.TextChoices):

        NEW_MESSAGE = (
            "NEW_MESSAGE",
            "Nouveau message"
        )

        NEW_CLIENT = (
            "NEW_CLIENT",
            "Nouveau client"
        )

        TRANSFER = (
            "TRANSFER",
            "Transfert"
        )

        SALE = (
            "SALE",
            "Vente"
        )


    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )


    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices
    )


    message = models.TextField()


    read = models.BooleanField(
        default=False
    )


    created_at = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:
        ordering = [
            "-created_at"
        ]







class ConversationAnalytics(models.Model):
    """
    Analytics IA et business
    """


    session = models.OneToOneField(
        WhatsAppSession,
        on_delete=models.CASCADE,
        related_name="analytics"
    )


    total_messages = models.PositiveIntegerField(
        default=0
    )


    response_time_seconds = models.PositiveIntegerField(
        default=0
    )


    ai_messages_count = models.PositiveIntegerField(
        default=0
    )


    agent_messages_count = models.PositiveIntegerField(
        default=0
    )


    generated_sale = models.BooleanField(
        default=False
    )


    sale_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )


    main_intent = models.CharField(
        max_length=100,
        default="UNKNOWN",
        db_index=True
    )


    confidence = models.FloatField(
        default=0
    )


    created_at = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:
        ordering = [
            "-created_at"
        ]



    def __str__(self):
        return f"Analytics {self.session.client_phone}"








class MessageIntent(models.Model):
    """
    Intentions détectées automatiquement
    """

    session = models.ForeignKey(
        WhatsAppSession,
        on_delete=models.CASCADE,
        related_name="intents"
    )

    intent = models.CharField(
        max_length=100,
        blank=True,
        default="UNKNOWN",
        db_index=True
    )

    confidence = models.FloatField(
        default=1.0
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )


    class Meta:
        ordering = ["-created_at"]


    def __str__(self):
        return self.intent



class ConversationEvent(models.Model):
    """
    Tracking comportement utilisateur
    """

    class EventType(models.TextChoices):

        MESSAGE_RECEIVED = (
            "MESSAGE_RECEIVED",
            "Message reçu"
        )

        MESSAGE_SENT = (
            "MESSAGE_SENT",
            "Message envoyé"
        )

        PRODUCT_SEARCH = (
            "PRODUCT_SEARCH",
            "Recherche produit"
        )

        PRICE_REQUEST = (
            "PRICE_REQUEST",
            "Demande prix"
        )

        ORDER_INTENT = (
            "ORDER_INTENT",
            "Intention commande"
        )

        HUMAN_TRANSFER = (
            "HUMAN_TRANSFER",
            "Transfert humain"
        )

        PURCHASE = (
            "PURCHASE",
            "Achat"
        )


    session = models.ForeignKey(
        WhatsAppSession,
        on_delete=models.CASCADE,
        related_name="events"
    )


    event_type = models.CharField(
        max_length=50,
        choices=EventType.choices,
        db_index=True
    )


    metadata = models.JSONField(
        default=dict,
        blank=True
    )


    created_at = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:
        ordering = [
            "-created_at"
        ]


    def __str__(self):
        return f"{self.event_type} - {self.session.client_phone}"



class CustomerProfile(models.Model):
    """
    Profil comportemental client Polyraaga
    """

    session = models.OneToOneField(
        WhatsAppSession,
        on_delete=models.CASCADE,
        related_name="profile"
    )


    favorite_categories = models.JSONField(
        default=list,
        blank=True
    )


    searched_products = models.JSONField(
        default=list,
        blank=True
    )


    purchase_score = models.FloatField(
        default=0
    )


    total_interactions = models.PositiveIntegerField(
        default=0
    )


    created_at = models.DateTimeField(
        auto_now_add=True
    )


    updated_at = models.DateTimeField(
        auto_now=True
    )


    class Meta:
        ordering = [
            "-updated_at"
        ]


    def __str__(self):
        return f"Profil {self.session.client_phone}"