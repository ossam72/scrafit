"""
Scrafit — Scrapers de prix
Scraper de base + stratégie agents terrain (fallback si pas de site web)
"""

import requests
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)


class ScrafitScraper:
    """
    Scraper principal de Scrafit.
    Pour les marchés sans site web, les agents terrain utilisent l'API mobile.
    Pour les sites scrapables (supermarchés en ligne), on fait du HTML scraping.
    """

    def __init__(self, market):
        self.market = market
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'ScrafitBot/1.0 (scrafit.bf ; contact@scrafit.bf)',
        })

    def run(self):
        """Lance le scraping et retourne le nombre d'enregistrements créés."""
        if not self.market.url:
            logger.info(f"{self.market.name} n'a pas d'URL — mode agents terrain uniquement")
            return 0

        try:
            response = self.session.get(self.market.url, timeout=15)
            response.raise_for_status()
            return self._parse(response.text)
        except requests.RequestException as e:
            logger.error(f"Erreur scraping {self.market.name}: {e}")
            return 0

    def _parse(self, html):
        """Parse le HTML et crée les PriceRecord. À adapter par marché."""
        soup = BeautifulSoup(html, 'lxml')
        count = 0

        # Structure générique — à spécialiser par site
        # Exemple : <div class="product-price" data-product="riz" data-price="500">
        for el in soup.select('[data-price]'):
            try:
                product_name = el.get('data-product', '').strip()
                price_raw    = el.get('data-price', '0').replace(' ', '').replace(',', '')
                price        = int(float(price_raw))
                unit         = el.get('data-unit', 'kg')

                if product_name and price > 0:
                    self._save_price(product_name, price, unit)
                    count += 1
            except (ValueError, TypeError) as e:
                logger.debug(f"Impossible de parser l'élément: {e}")

        return count

    def _save_price(self, product_name, price, unit):
        """Cherche le produit dans le catalogue et sauvegarde le relevé."""
        from apps.catalogue.models import Product
        from apps.prices.models import PriceRecord

        product = Product.objects.filter(
            name__icontains=product_name, status='active'
        ).first()

        if product:
            PriceRecord.objects.create(
                product=product,
                market=self.market,
                price=price,
                unit=unit,
                recorded_by='scraper',
                is_verified=False,
            )
