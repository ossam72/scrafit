# Generated manually for ServiceZone model
# This file was created manually due to Celery dependency issues

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('catalogue', '0007_brand_banner_url'),
    ]

    operations = [
        migrations.CreateModel(
            name='ServiceZone',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=200, verbose_name='Nom de la zone')),
                ('slug', models.SlugField(max_length=220, unique=True)),
                ('description', models.TextField(blank=True, verbose_name='Description')),
                ('latitude', models.DecimalField(decimal_places=6, max_digits=9, verbose_name='Latitude')),
                ('longitude', models.DecimalField(decimal_places=6, max_digits=9, verbose_name='Longitude')),
                ('radius_km', models.PositiveIntegerField(default=5, verbose_name='Rayon en km')),
                ('status', models.CharField(choices=[('pending', 'En attente d\'approbation'), ('approved', 'Approuvée - Service disponible'), ('coming_soon', 'Bientôt disponible'), ('rejected', 'Rejetée')], default='pending', max_length=20)),
                ('is_active', models.BooleanField(default=True, verbose_name='Zone active')),
                ('payment_allowed', models.BooleanField(default=True, verbose_name='Paiement autorisé')),
                ('city', models.CharField(default='Ouagadougou', max_length=100, verbose_name='Ville')),
                ('region', models.CharField(blank=True, max_length=100, verbose_name='Région')),
                ('country', models.CharField(default='Burkina Faso', max_length=100, verbose_name='Pays')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Zone de service',
                'verbose_name_plural': 'Zones de service',
                'ordering': ['country', 'city', 'name'],
            },
        ),
    ]