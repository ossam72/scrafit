"""
Scrafit — CRM
Modèles additifs : organisation (squelette multi-tenant), tags clients, notes agents.
"""

from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Organization(models.Model):
    """
    Squelette minimal pour le futur multi-tenant.
    Tant qu'une seule organisation existe (la vôtre), rien ne change dans le comportement.
    Sera enrichi plus tard : logo, domaine personnalisé, plan tarifaire.
    """
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Tag(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.SET_NULL, null=True, blank=True, related_name='tags'
    )
    name = models.CharField(max_length=50)
    slug = models.SlugField(max_length=60, blank=True)
    color = models.CharField(max_length=7, default='#0A66C2')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        unique_together = ('organization', 'slug')

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class CustomerTag(models.Model):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='crm_tags'
    )
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE, related_name='customers')
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='tags_assigned'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('customer', 'tag')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.customer} — {self.tag}"


class CustomerNote(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.SET_NULL, null=True, blank=True, related_name='notes'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='crm_notes'
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='notes_written'
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Note sur {self.customer} — {self.created_at:%d/%m/%Y}"