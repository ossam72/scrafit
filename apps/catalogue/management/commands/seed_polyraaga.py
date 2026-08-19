"""
Polyraaga — Seed complet
6 piliers, catégories 2 niveaux (mega-menu), marques, variantes, images placeholder.

Usage :
  python manage.py seed_polyraaga
  python manage.py seed_polyraaga --flush     (supprime avant de recréer)
"""
import random
import io
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Count
from PIL import Image, ImageDraw, ImageFont

from apps.catalogue.models import (
    Category, Product, ProductImage, Brand,
    Attribute, AttributeValue, ProductVariant,
)
from apps.users.models import User


PILIER_COLORS = {
    'global':  (26, 107, 58),
    'meebo':   (192, 98, 42),
    'laafi':   (232, 130, 12),
    'service': (45, 90, 214),
    'riibo':   (217, 48, 108),
    'travel':  (23, 130, 189),
}

# ── Arborescence catégories : Département (niveau 0) > Sous-catégorie (niveau 1) ──
CATEGORY_TREE = {
    'global': {
        'Électronique': ['Smartphones', 'Écouteurs & Audio', 'Accessoires téléphone'],
        'Mode': ['Vêtements homme', 'Vêtements femme', 'Chaussures'],
        'Maison & Cuisine': ['Ustensiles', 'Art de la table'],
        'Épicerie sèche': ['Céréales', 'Jus & Boissons'],
    },
    'meebo': {
        'Matériaux de construction': ['Ciment & Béton', 'Fer & Métaux', 'Briques'],
        'Décoration': ['Peinture', 'Carrelage', 'Rideaux & Textile déco'],
        'Outillage': ['Outils à main', 'Outillage électroportatif'],
        'Artisanat': ['Vannerie', 'Sculptures'],
    },
    'laafi': {
        'Santé & Bien-être': ['Compléments alimentaires', 'Hygiène'],
        'Parapharmacie': ['Soins visage', 'Soins corps'],
    },
    'service': {
        'Prestations à domicile': ['Ménage', 'Plomberie', 'Électricité'],
        'Artisans BTP': ['Maçonnerie', 'Peinture bâtiment'],
    },
    'riibo': {
        'Fruits & Légumes': ['Fruits frais', 'Légumes frais'],
        'Boulangerie': ['Pain', 'Pâtisserie'],
        'Produits laitiers': ['Lait', 'Fromage & yaourts'],
        'Boissons': ['Eaux & Sodas', 'Jus frais'],
    },
    'travel': {
        'Billets': ['Bus inter-villes', 'Vols intérieurs'],
        'Hébergement': ['Hôtels Ouagadougou', 'Hôtels Bobo-Dioulasso'],
    },
}

TEMPLATES = {
    'global': [
        ("Smartphone Android {n}Go", 'Smartphones', (45000, 180000), 'unité'),
        ("Écouteurs Bluetooth sans fil", 'Écouteurs & Audio', (5000, 25000), 'unité'),
        ("Chargeur solaire portable", 'Accessoires téléphone', (8000, 22000), 'unité'),
        ("Boubou wax homme", 'Vêtements homme', (12000, 35000), 'unité'),
        ("Robe pagne femme", 'Vêtements femme', (10000, 30000), 'unité'),
        ("Sandales artisanales en cuir", 'Chaussures', (6000, 18000), 'paire'),
        ("Marmite en aluminium {n}L", 'Ustensiles', (3500, 15000), 'unité'),
        ("Service à thé traditionnel", 'Art de la table', (7000, 20000), 'set'),
        ("Riz local étuvé", 'Céréales', (450, 600), 'kg'),
        ("Mil blanc", 'Céréales', (350, 500), 'kg'),
        ("Jus de bissap artisanal", 'Jus & Boissons', (500, 1200), 'litre'),
    ],
    'meebo': [
        ("Sac de ciment CPJ 35 (50kg)", 'Ciment & Béton', (5500, 6500), 'sac'),
        ("Fer à béton 8mm (barre 6m)", 'Fer & Métaux', (4500, 6000), 'barre'),
        ("Brique de 15 (lot de 50)", 'Briques', (15000, 20000), 'lot'),
        ("Peinture façade 20L", 'Peinture', (18000, 28000), 'bidon'),
        ("Carrelage 60x60 (m²)", 'Carrelage', (6500, 12000), 'm²'),
        ("Truelle de maçon", 'Outils à main', (2500, 4500), 'unité'),
        ("Bétonnière électrique 140L", 'Outillage électroportatif', (180000, 280000), 'unité'),
        ("Panier tressé décoratif", 'Vannerie', (4000, 12000), 'unité'),
        ("Masque africain sculpté", 'Sculptures', (8000, 25000), 'unité'),
    ],
    'laafi': [
        ("Complément vitamine C {n}cp", 'Compléments alimentaires', (3500, 8500), 'boîte'),
        ("Gel douche antiseptique", 'Hygiène', (1500, 3500), 'unité'),
        ("Crème hydratante visage", 'Soins visage', (4500, 12000), 'pot'),
        ("Savon noir traditionnel", 'Soins corps', (1000, 2500), 'unité'),
    ],
    'service': [
        ("Prestation ménage à domicile (4h)", 'Ménage', (8000, 15000), 'prestation'),
        ("Intervention plomberie", 'Plomberie', (10000, 35000), 'intervention'),
        ("Installation électrique point lumineux", 'Électricité', (5000, 12000), 'point'),
        ("Maçon journalier", 'Maçonnerie', (7500, 12000), 'jour'),
    ],
    'riibo': [
        ("Bananes mûres", 'Fruits frais', (500, 1000), 'kg'),
        ("Tomates fraîches", 'Légumes frais', (400, 800), 'kg'),
        ("Pain complet", 'Pain', (200, 400), 'unité'),
        ("Croissant artisanal", 'Pâtisserie', (300, 600), 'unité'),
        ("Lait frais local 1L", 'Lait', (700, 1200), 'litre'),
        ("Yaourt nature (pack 4)", 'Fromage & yaourts', (1200, 2000), 'pack'),
        ("Eau minérale 1.5L", 'Eaux & Sodas', (400, 700), 'unité'),
        ("Jus d'orange pressé", 'Jus frais', (800, 1500), 'litre'),
    ],
    'travel': [
        ("Billet bus Ouaga - Bobo", 'Bus inter-villes', (5000, 8000), 'billet'),
        ("Vol intérieur Ouaga - Bobo", 'Vols intérieurs', (45000, 80000), 'billet'),
        ("Nuit hôtel 3 étoiles Ouaga", 'Hôtels Ouagadougou', (25000, 55000), 'nuit'),
        ("Nuit hôtel Bobo-Dioulasso", 'Hôtels Bobo-Dioulasso', (18000, 40000), 'nuit'),
    ],
}

BRANDS = [
    ("Xiaomi", '📱', '#ff6900'),
    ("Samsung", '📱', '#1428a0'),
    ("SEB", '🍳', '#e30613'),
    ("L'Oréal", '💄', '#000000'),
    ("Nivea", '🧴', '#003399'),
]


class Command(BaseCommand):
    help = "Seed complet Polyraaga : catégories, marques, produits, variantes, images."

    def add_arguments(self, parser):
        parser.add_argument('--flush', action='store_true', help='Supprime les données avant de recréer')
        parser.add_argument('--count', type=int, default=80, help='Nombre total de produits à créer')

    def handle(self, *args, **options):
        if options['flush']:
            self.stdout.write('Suppression des anciennes données...')
            ProductImage.objects.all().delete()
            ProductVariant.objects.all().delete()
            Product.objects.all().delete()
            Category.objects.all().delete()
            Brand.objects.all().delete()

        seller = self.get_or_create_seller()
        self.stdout.write(f'Vendeur : {seller.username}')

        categories = self.create_categories()
        self.stdout.write(f'{Category.objects.count()} catégories.')

        brands = self.create_brands()
        self.stdout.write(f'{len(brands)} marques.')

        couleur, taille = self.create_attributes()

        created = self.create_products(categories, seller, brands, couleur, taille, options['count'])
        self.stdout.write(self.style.SUCCESS(f'{created} produits créés avec images et variantes.'))

        stats = list(Product.objects.values('pilier').annotate(n=Count('id')).order_by('pilier'))
        for s in stats:
            self.stdout.write(f"  {s['pilier']}: {s['n']} produits")

    # ────────────────────────────────────────────
    def get_or_create_seller(self):
        seller = User.objects.filter(role=User.Role.SELLER).first()
        if seller:
            return seller
        seller = User.objects.create_user(
            username='vendeur_demo',
            email='vendeur@polyraaga.bf',
            password='Polyraaga2026!',
            role=User.Role.SELLER,
            city='Ouagadougou',
        )
        self.stdout.write(self.style.WARNING(
            f'Vendeur créé : vendeur_demo / Polyraaga2026!'
        ))
        return seller

    def create_categories(self):
        with transaction.atomic():
            for pilier, departments in CATEGORY_TREE.items():
                for i, (dept_name, subcats) in enumerate(departments.items()):
                    dept, _ = Category.objects.get_or_create(
                        name=dept_name,
                        parent=None,
                        defaults={'order': i, 'icon': self.icon_for_pilier(pilier)},
                    )
                    for j, subcat_name in enumerate(subcats):
                        Category.objects.get_or_create(
                            name=subcat_name,
                            parent=dept,
                            defaults={'order': j},
                        )
        return {c.name: c for c in Category.objects.all()}

    def icon_for_pilier(self, pilier):
        return {
            'global': '🌍', 'meebo': '🏗️', 'laafi': '💊',
            'service': '🛠️', 'riibo': '🥦', 'travel': '✈️',
        }.get(pilier, '📦')

    def create_brands(self):
        brands = []
        for name, icon, color in BRANDS:
            b, _ = Brand.objects.get_or_create(
                name=name,
                defaults={'icon': icon, 'background': color, 'is_featured': True},
            )
            brands.append(b)
        return brands

    def create_attributes(self):
        couleur, _ = Attribute.objects.get_or_create(name='Couleur')
        taille, _ = Attribute.objects.get_or_create(name='Taille')
        for val, hexcode in [('Noir', '#1a1a1a'), ('Blanc', '#ffffff'), ('Rouge', '#c0392b'), ('Bleu', '#2d5ad6')]:
            AttributeValue.objects.get_or_create(attribute=couleur, value=val, defaults={'hex_color': hexcode})
        for val in ['S', 'M', 'L', 'XL']:
            AttributeValue.objects.get_or_create(attribute=taille, value=val)
        return couleur, taille

    def create_products(self, categories, seller, brands, couleur, taille, target_count):
        created = 0
        piliers = list(TEMPLATES.keys())

        while created < target_count:
            pilier = random.choice(piliers)
            name_tpl, subcat_name, price_range, unit = random.choice(TEMPLATES[pilier])
            n = random.choice([16, 32, 64, 128])
            name = name_tpl.format(n=n) if '{n}' in name_tpl else name_tpl

            price = random.randint(*price_range)
            on_sale = random.random() < 0.3
            compare_price = int(price * random.uniform(1.15, 1.4)) if on_sale else None
            stock = random.choice([0, 3, 5, 8, 15, 30, 50, 99])
            featured = random.random() < 0.15
            suffix = f" #{created + 1}"

            category = categories.get(subcat_name)
            if not category:
                continue

            product = Product.objects.create(
                seller=seller,
                category=category,
                pilier=pilier,
                name=f"{name}{suffix}",
                description=f"{name} — disponible sur Polyraaga, livraison rapide à Ouagadougou et environs.",
                price=Decimal(price),
                compare_price=Decimal(compare_price) if compare_price else None,
                stock=stock,
                unit=unit,
                status='active',
                is_featured=featured,
            )

            if random.random() < 0.4:
                product.brands.add(random.choice(brands))

            self.attach_placeholder_image(product, pilier, name)

            if pilier == 'global' and 'Vêtements' in category.parent.name if category.parent else False:
                self.create_variants(product, couleur, taille)

            created += 1

        return created

    def attach_placeholder_image(self, product, pilier, name):
        """Génère une image placeholder colorée localement — aucun réseau requis."""
        color = PILIER_COLORS.get(pilier, (26, 107, 58))
        img = Image.new('RGB', (800, 800), color=color)
        draw = ImageDraw.Draw(img)
        text = name[:28]
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
        draw.text((40, 380), text, fill=(255, 255, 255), font=font)
        draw.text((40, 40), product.get_pilier_display()[:20], fill=(255, 255, 255, 180), font=font)

        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=82)
        buffer.seek(0)

        image_obj = ProductImage(product=product, is_main=True, alt_text=product.name)
        image_obj.image.save(f"{product.slug}.jpg", ContentFile(buffer.read()), save=True)

    def create_variants(self, product, couleur, taille):
        couleurs = list(AttributeValue.objects.filter(attribute=couleur))
        tailles = list(AttributeValue.objects.filter(attribute=taille))
        for c in random.sample(couleurs, k=min(2, len(couleurs))):
            for t in random.sample(tailles, k=min(2, len(tailles))):
                variant = ProductVariant.objects.create(
                    product=product,
                    stock=random.randint(0, 20),
                )
                variant.attribute_values.set([c, t])