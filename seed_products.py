import random
from decimal import Decimal
from apps.catalogue.models import Product, Category
from django.db.models import Count

SELLER_ID = 1

categories = {
    'global': [
        Category.objects.get_or_create(slug='electronique', defaults={'name': 'Électronique'})[0],
        Category.objects.get_or_create(slug='vetements', defaults={'name': 'Vêtements'})[0],
        Category.objects.get_or_create(slug='maison-cuisine', defaults={'name': 'Maison & Cuisine'})[0],
        Category.objects.get_or_create(slug='cereales', defaults={'name': 'Céréales'})[0],
        Category.objects.get_or_create(slug='jus', defaults={'name': 'Jus & Boissons'})[0],
    ],
    'meebo': [
        Category.objects.get_or_create(slug='ciment-materiaux', defaults={'name': 'Ciment & Matériaux'})[0],
        Category.objects.get_or_create(slug='decoration', defaults={'name': 'Décoration'})[0],
        Category.objects.get_or_create(slug='outillage', defaults={'name': 'Outillage'})[0],
        Category.objects.get_or_create(slug='artisanat', defaults={'name': 'Artisanat'})[0],
    ],
    'laafi': [
        Category.objects.get_or_create(slug='sante-bien-etre', defaults={'name': 'Santé & Bien-être'})[0],
        Category.objects.get_or_create(slug='parapharmacie', defaults={'name': 'Parapharmacie'})[0],
    ],
    'service': [
        Category.objects.get_or_create(slug='services-prestations', defaults={'name': 'Services & Prestations'})[0],
    ],
}

templates = {
    'global': [
        ("Smartphone Android {n}Go", 'electronique', (45000, 180000), 'unité'),
        ("Écouteurs Bluetooth sans fil", 'electronique', (5000, 25000), 'unité'),
        ("Chargeur solaire portable", 'electronique', (8000, 22000), 'unité'),
        ("Boubou wax homme", 'vetements', (12000, 35000), 'unité'),
        ("Robe pagne femme", 'vetements', (10000, 30000), 'unité'),
        ("Sandales artisanales en cuir", 'vetements', (6000, 18000), 'paire'),
        ("Marmite en aluminium {n}L", 'maison-cuisine', (3500, 15000), 'unité'),
        ("Service à thé traditionnel", 'maison-cuisine', (7000, 20000), 'set'),
        ("Riz local étuvé", 'cereales', (450, 600), 'kg'),
        ("Mil blanc", 'cereales', (350, 500), 'kg'),
        ("Maïs jaune", 'cereales', (300, 450), 'kg'),
        ("Jus de bissap artisanal", 'jus', (500, 1200), 'litre'),
        ("Jus de gingembre", 'jus', (600, 1300), 'litre'),
    ],
    'meebo': [
        ("Sac de ciment CPJ 35 (50kg)", 'ciment-materiaux', (5500, 6500), 'sac'),
        ("Fer à béton 8mm (barre 6m)", 'ciment-materiaux', (4500, 6000), 'barre'),
        ("Brique de 15 (lot de 50)", 'ciment-materiaux', (15000, 20000), 'lot'),
        ("Peinture façade 20L", 'decoration', (18000, 28000), 'bidon'),
        ("Carrelage 60x60 (m²)", 'decoration', (6500, 12000), 'm²'),
        ("Rideau décoratif tissu wax", 'decoration', (8000, 18000), 'unité'),
        ("Truelle de maçon", 'outillage', (2500, 4500), 'unité'),
        ("Bétonnière électrique 140L", 'outillage', (180000, 280000), 'unité'),
        ("Niveau à bulle 60cm", 'outillage', (3500, 7000), 'unité'),
        ("Panier tressé décoratif", 'artisanat', (4000, 12000), 'unité'),
        ("Masque africain sculpté", 'artisanat', (8000, 25000), 'unité'),
    ],
    'laafi': [
        ("Paracétamol 500mg (boîte de 20)", 'sante-bien-etre', (400, 700), 'boîte'),
        ("Amoxicilline 500mg (boîte)", 'sante-bien-etre', (1200, 2000), 'boîte'),
        ("Gel hydroalcoolique 250ml", 'parapharmacie', (1200, 2000), 'flacon'),
        ("Thermomètre digital", 'parapharmacie', (3000, 5000), 'unité'),
        ("Vitamine C effervescente", 'sante-bien-etre', (1800, 2800), 'tube'),
        ("Tensiomètre électronique", 'sante-bien-etre', (15000, 28000), 'unité'),
        ("Masques chirurgicaux (boîte de 50)", 'parapharmacie', (2500, 4000), 'boîte'),
        ("Savon antiseptique", 'parapharmacie', (800, 1500), 'unité'),
    ],
    'service': [
        ("Service de plomberie à domicile", 'services-prestations', (4000, 8000), 'intervention'),
        ("Installation électrique", 'services-prestations', (6000, 12000), 'intervention'),
        ("Pose de carrelage", 'services-prestations', (12000, 20000), 'jour'),
        ("Peinture intérieure", 'services-prestations', (8000, 15000), 'pièce'),
        ("Réparation toiture", 'services-prestations', (10000, 25000), 'intervention'),
        ("Service de nettoyage post-construction", 'services-prestations', (15000, 30000), 'forfait'),
        ("Transport de matériaux (camion)", 'services-prestations', (10000, 20000), 'course'),
        ("Pose de climatisation", 'services-prestations', (20000, 40000), 'unité'),
    ],
}

def cat_by_slug(slug):
    return Category.objects.get(slug=slug)

created = 0
TARGET = 110
piliers_cycle = ['global', 'meebo', 'laafi', 'service']
i = 0

while created < TARGET:
    pilier = piliers_cycle[i % 4]
    name_tpl, cat_slug, price_range, unit = random.choice(templates[pilier])
    n = random.choice([16, 32, 64, 128])
    name = name_tpl.format(n=n) if '{n}' in name_tpl else name_tpl

    price = random.randint(*price_range)
    on_sale = random.random() < 0.3
    compare_price = int(price * random.uniform(1.15, 1.4)) if on_sale else None
    stock = random.choice([0, 3, 5, 8, 15, 30, 50, 99])
    featured = random.random() < 0.15

    suffix = f" #{created+1}"

    Product.objects.create(
        seller_id=SELLER_ID,
        category=cat_by_slug(cat_slug),
        pilier=pilier,
        name=f"{name}{suffix}",
        description=f"{name} — disponible sur Polyraaga, livraison rapide a Ouagadougou et environs.",
        price=Decimal(price),
        compare_price=Decimal(compare_price) if compare_price else None,
        stock=stock,
        unit=unit,
        status='active',
        is_featured=featured,
    )
    created += 1
    i += 1

print(f"{created} produits crees avec succes.")
print(list(Product.objects.values('pilier').annotate(n=Count('id')).order_by('pilier')))