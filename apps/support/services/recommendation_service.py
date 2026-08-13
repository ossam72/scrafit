from apps.catalogue.models import Product


class RecommendationService:
    """
    Moteur de recommandation Polyraaga.

    Version MVP :
    - recherche par mots-clés
    - suggestions produits similaires

    Évolution future :
    - Machine Learning
    - collaborative filtering
    - embeddings IA
    """

    def search_products(
        self,
        keyword,
        limit=5
    ):

        products = Product.objects.filter(
            name__icontains=keyword
        )[:limit]


        results = []

        for product in products:

            results.append(
                {
                    "id": product.id,
                    "name": product.name,
                    "price": str(product.price),
                }
            )

        return results



    def recommend(
        self,
        message
    ):

        text = message.lower()


        keywords = [
            "casque",
            "souris",
            "clavier",
            "chargeur",
            "téléphone",
            "ordinateur",
            "trépied"
        ]


        for keyword in keywords:

            if keyword in text:

                return {
                    "type": "PRODUCT_RECOMMENDATION",
                    "keyword": keyword,
                    "products": self.search_products(keyword)
                }


        return {
            "type": "NO_RECOMMENDATION",
            "products": []
        }