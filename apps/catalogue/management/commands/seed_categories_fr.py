"""
Seed / mise à jour des 10 catégories FR (style Flipkart, header rond).
Images attendues dans seed_assets/categories/ à la racine du projet.

Usage :
  python manage.py seed_categories_fr
"""
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from apps.catalogue.models import Category

CATEGORIES = [
    {"slug": "frais",          "name": "Poissonnerie & Produits Frais",   "icon": "🐟", "order": 1, "image": "frais.webp"},
    {"slug": "materiaux",      "name": "Matériaux & Outils",              "icon": "🛠️", "order": 2, "image": "materiaux.png"},
    {"slug": "electromenager", "name": "Appareils Électroménagers",       "icon": "🔌", "order": 3, "image": "electromenager.webp"},
    {"slug": "audio",          "name": "Audio & Montres Connectées",      "icon": "🎧", "order": 4, "image": "audio.webp"},
    {"slug": "electronique",   "name": "Électronique & Accessoires",      "icon": "💻", "order": 5, "image": "electronique.webp"},
    {"slug": "mobiles",        "name": "Mobiles & Téléphones",            "icon": "📱", "order": 6, "image": "mobiles.webp"},
    {"slug": "mode",           "name": "Mode & Accessoires",              "icon": "👗", "order": 7, "image": "mode.webp"},
    {"slug": "sante",          "name": "Santé & Pharmacie",               "icon": "💊", "order": 8, "image": "sante.webp"},
    {"slug": "entretien",      "name": "Entretien & Nettoyage",           "icon": "🧴", "order": 9, "image": "entretien.webp"},
    {"slug": "polycafe",       "name": "PolyCafé",                       "icon": "☕", "order": 10, "image": "polycafe.png"},
]

SEED_DIR = settings.BASE_DIR / "seed_assets" / "categories"


class Command(BaseCommand):
    help = "Crée/actualise les 10 catégories FR avec leurs images (header façon Flipkart)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force-image", action="store_true",
            help="Réécrase l'image même si la catégorie en a déjà une.",
        )

    def handle(self, *args, **options):
        if not SEED_DIR.exists():
            self.stderr.write(self.style.ERROR(
                f"Dossier introuvable : {SEED_DIR}\n"
                "→ Dézippe seed_assets.zip à la racine du projet avant de lancer cette commande."
            ))
            return

        for data in CATEGORIES:
            cat, created = Category.objects.update_or_create(
                slug=data["slug"],
                defaults={
                    "name": data["name"],
                    "icon": data["icon"],
                    "order": data["order"],
                    "is_active": True,
                    "is_featured": True,
                },
            )

            needs_image = created or options["force_image"] or not cat.image
            if needs_image:
                img_path = SEED_DIR / data["image"]
                if img_path.exists():
                    with open(img_path, "rb") as f:
                        cat.image.save(data["image"], File(f), save=True)
                    self.stdout.write(self.style.SUCCESS(f"  ✓ image → {cat.name}"))
                else:
                    self.stdout.write(self.style.WARNING(f"  ⚠ image manquante : {img_path}"))

            action = "créée" if created else "mise à jour"
            self.stdout.write(f"{action} : {cat.name} ({cat.slug})")

        self.stdout.write(self.style.SUCCESS(f"\n{len(CATEGORIES)} catégories synchronisées."))