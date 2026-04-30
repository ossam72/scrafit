# 🌍 Scrafit — Plateforme E-Commerce Africaine

**Université Virtuelle du Burkina Faso | Licence 3 MI | 2025-2026**

## Installation rapide

```bash
# 1. Activer le venv
venv\Scripts\activate

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Copier le .env (déjà configuré)
# Vérifier que DATABASE_URL pointe vers scrafit_db

# 4. Migrations
python manage.py makemigrations users catalogue orders payments prices
python manage.py migrate

# 5. Superuser
python manage.py createsuperuser

# 6. Lancer
python manage.py runserver
```

## Structure
- `apps/users` — Authentification, profils, rôles
- `apps/catalogue` — Produits, catégories, panier, recherche
- `apps/orders` — Commandes, livraison
- `apps/payments` — Mobile Money (Orange, Moov, Wave), CinetPay
- `apps/prices` — Suivi prix marchés, scraping, alertes, dashboard

## Technologies
Python 3.12 · Django 5 · PostgreSQL · Redis · Celery · Bootstrap 5 · Plotly
