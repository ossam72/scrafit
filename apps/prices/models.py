"""
Scrafit — Modèles Prices
MarketSource, PriceRecord, PriceTrend, PriceAlert
Le coeur du différenciateur africain de Scrafit
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone


class MarketSource(models.Model):
    """Source de données prix : marché local, supermarché, boutique en ligne."""

    class SourceType(models.TextChoices):
        MARKET      = 'market',      _('Marché local')
        SUPERMARKET = 'supermarket', _('Supermarché')
        ONLINE      = 'online',      _('Boutique en ligne')
        WHOLESALER  = 'wholesaler',  _('Grossiste')

    name        = models.CharField(max_length=200, verbose_name=_('Nom du marché'))
    slug        = models.SlugField(unique=True, max_length=220)
    source_type = models.CharField(max_length=20, choices=SourceType.choices, default=SourceType.MARKET)
    city        = models.CharField(max_length=100, default='Ouagadougou')
    address     = models.CharField(max_length=300, blank=True)
    latitude    = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude   = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    url         = models.URLField(blank=True, help_text=_('URL si scrapable'))
    is_active   = models.BooleanField(default=True)
    scrape_interval_hours = models.PositiveIntegerField(default=24,
                            help_text=_('Fréquence de scraping en heures'))
    last_scraped = models.DateTimeField(null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Source de marché')
        verbose_name_plural = _('Sources de marchés')
        ordering = ['city', 'name']

    def __str__(self):
        return f"{self.name} ({self.city})"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(f"{self.name}-{self.city}")
        super().save(*args, **kwargs)


class PriceRecord(models.Model):
    """Un relevé de prix unitaire à un instant T."""

    class RecordedBy(models.TextChoices):
        SCRAPER = 'scraper', _('Scraper automatique')
        AGENT   = 'agent',   _('Agent terrain')
        USER    = 'user',    _('Utilisateur')

    product     = models.ForeignKey('catalogue.Product', on_delete=models.CASCADE,
                                     related_name='price_records',
                                     help_text=_('Produit concerné'))
    market      = models.ForeignKey(MarketSource, on_delete=models.CASCADE,
                                     related_name='price_records')
    price       = models.DecimalField(max_digits=10, decimal_places=0,
                                      help_text=_('Prix en FCFA'))
    unit        = models.CharField(max_length=50, default='kg',
                                   help_text=_('Unité (kg, sac 50kg, litre...)'))
    recorded_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.CharField(max_length=20, choices=RecordedBy.choices,
                                    default=RecordedBy.AGENT)
    agent       = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                     on_delete=models.SET_NULL,
                                     limit_choices_to={'role': 'agent'})
    is_verified = models.BooleanField(default=False,
                                      help_text=_('Vérifié par un admin ou recoupé avec d\'autres sources'))
    notes       = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name = _('Relevé de prix')
        verbose_name_plural = _('Relevés de prix')
        ordering = ['-recorded_at']
        indexes = [
            models.Index(fields=['product', 'market', 'recorded_at']),
            models.Index(fields=['recorded_at']),
        ]

    def __str__(self):
        return f"{self.product.name} — {self.price} FCFA/{self.unit} @ {self.market.name}"

    @classmethod
    def latest_price(cls, product, market=None):
        """Prix le plus récent pour un produit (et optionnellement un marché)."""
        qs = cls.objects.filter(product=product)
        if market:
            qs = qs.filter(market=market)
        return qs.order_by('-recorded_at').first()

    @classmethod
    def price_variation(cls, product, days=7):
        """Variation de prix sur N jours en pourcentage."""
        from datetime import timedelta
        since = timezone.now() - timedelta(days=days)
        recent = cls.objects.filter(product=product, recorded_at__gte=since).order_by('recorded_at')
        if recent.count() < 2:
            return None
        first_price = recent.first().price
        last_price  = recent.last().price
        if first_price == 0:
            return None
        return round(float((last_price - first_price) / first_price * 100), 2)


class PriceTrend(models.Model):
    """Agrégats pré-calculés par Celery (performance dashboard)."""

    class Period(models.TextChoices):
        DAILY   = 'daily',   _('Quotidien')
        WEEKLY  = 'weekly',  _('Hebdomadaire')
        MONTHLY = 'monthly', _('Mensuel')

    product     = models.ForeignKey('catalogue.Product', on_delete=models.CASCADE,
                                     related_name='price_trends')
    market      = models.ForeignKey(MarketSource, on_delete=models.CASCADE,
                                     related_name='price_trends')
    period      = models.CharField(max_length=10, choices=Period.choices)
    period_date = models.DateField(help_text=_('Date de début de la période'))
    avg_price   = models.DecimalField(max_digits=10, decimal_places=0)
    min_price   = models.DecimalField(max_digits=10, decimal_places=0)
    max_price   = models.DecimalField(max_digits=10, decimal_places=0)
    record_count = models.PositiveIntegerField(default=0)
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Tendance de prix')
        verbose_name_plural = _('Tendances de prix')
        unique_together = ['product', 'market', 'period', 'period_date']
        ordering = ['-period_date']

    def __str__(self):
        return f"{self.product.name} | {self.get_period_display()} | {self.avg_price} FCFA moy."


class PriceAlert(models.Model):
    """Alerte configurée par un utilisateur pour un produit."""

    class AlertType(models.TextChoices):
        BELOW      = 'below',      _('Prix passe sous le seuil')
        ABOVE      = 'above',      _('Prix dépasse le seuil')
        CHANGE_PCT = 'change_pct', _('Variation de % ou plus')

    class NotifyVia(models.TextChoices):
        EMAIL    = 'email',    'Email'
        SMS      = 'sms',     'SMS'
        WHATSAPP = 'whatsapp', 'WhatsApp'

    user            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                         related_name='price_alerts')
    product         = models.ForeignKey('catalogue.Product', on_delete=models.CASCADE,
                                         related_name='price_alerts')
    market          = models.ForeignKey(MarketSource, null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         help_text=_('Laisser vide = tous les marchés'))
    alert_type      = models.CharField(max_length=20, choices=AlertType.choices)
    threshold_price = models.DecimalField(max_digits=10, decimal_places=0, null=True, blank=True,
                                          help_text=_('Seuil en FCFA'))
    threshold_pct   = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                          help_text=_('Seuil en % (pour CHANGE_PCT)'))
    notify_via      = models.CharField(max_length=20, choices=NotifyVia.choices,
                                        default=NotifyVia.EMAIL)
    is_active       = models.BooleanField(default=True)
    last_triggered  = models.DateTimeField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Alerte prix')
        verbose_name_plural = _('Alertes prix')
        ordering = ['-created_at']

    def __str__(self):
        return f"Alerte {self.get_alert_type_display()} — {self.product.name} — {self.user}"
