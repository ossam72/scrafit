from django.db.models import Q, Case, When, Value, IntegerField

from apps.catalogue.models import Product


class CatalogueService:
    """
    Moteur recherche catalogue Polyraaga.
    """


    STOP_WORDS = {
        "je", "cherche", "recherche", "veux", "voudrais", "voir",
        "trouver", "acheter", "commande", "commander", "un", "une",
        "des", "le", "la", "les", "du", "de", "pour", "svp", "vous", "moi",
    }


    SEARCH_SYNONYMS = {

        "casque": ["casque", "ecouteur", "bluetooth"],
        "telephone": ["telephone", "smartphone", "mobile", "android", "iphone"],
        "smartphone": ["telephone", "mobile", "android"],
        "tondeuse": ["tondeuse", "rasoir", "coupe", "barbe"],
        "ordinateur": ["ordinateur", "pc", "laptop"],
        "medicament": ["medicament", "sante", "paracetamol", "amoxicilline"],

    }


    MAX_RESULTS = 5
    MAX_PHOTOS = 3


    def normalize_text(self, text):

        replacements = {
            "é": "e", "è": "e", "ê": "e", "ë": "e", "à": "a", "â": "a",
            "ä": "a", "ô": "o", "ö": "o", "î": "i", "ï": "i", "ù": "u", "û": "u",
        }

        text = text.lower()

        for old, new in replacements.items():
            text = text.replace(old, new)

        return text.replace("?", "").replace(",", "").replace(".", "").strip()


    def extract_keywords(self, message):

        text = self.normalize_text(message)
        words = text.split()
        keywords = []

        for word in words:

            if word in self.STOP_WORDS:
                continue

            keywords.append(word)

            if word in self.SEARCH_SYNONYMS:
                keywords.extend(self.SEARCH_SYNONYMS[word])

        return list(set(keywords))


    def build_query(self, keywords):

        query = Q()

        for word in keywords:

            query |= (
                Q(name__icontains=word)
                | Q(description__icontains=word)
                | Q(slug__icontains=word)
                | Q(pilier__icontains=word)
                | Q(category__name__icontains=word)
            )

        return query


    def search(self, message):

        keywords = self.extract_keywords(message)

        if not keywords:

            return {
                "type": "CATALOGUE",
                "message": (
                    "😊 Que recherchez-vous ?\n\n"
                    "Exemple :\n"
                    "📱 smartphone\n"
                    "🎧 casque\n"
                    "👕 vêtement"
                ),
                "products": [],
            }

        query = self.build_query(keywords)

        products = list(
            Product.objects
            .filter(query, status="active", stock__gt=0)
            .annotate(
                relevance=Case(
                    *[
                        When(name__icontains=word, then=Value(100))
                        for word in keywords
                    ],
                    default=Value(0),
                    output_field=IntegerField(),
                )
            )
            .order_by("-relevance", "-is_featured", "-views_count")
            [:self.MAX_RESULTS]
        )

        if not products:

            return {
                "type": "CATALOGUE",
                "message": (
                    "❌ Aucun produit trouvé.\n\n"
                    "Essayez avec un autre terme."
                ),
                "products": [],
            }

        response = "🛍️ Produits disponibles chez Polyraaga :\n\n"

        for product in products:

            response += (
                f"📌 {product.name}\n"
                f"💰 Prix : {product.price} FCFA\n"
                f"📦 Stock : {product.stock}\n"
            )

            if product.pilier:
                response += f"🏷️ Catégorie : {product.pilier}\n"

            response += "\n"

        photos_to_send = [p for p in products if p.main_image][: self.MAX_PHOTOS]

        if photos_to_send:
            response += "📸 Je vous envoie les photos juste après 👇\n\n"

        response += "😊 Souhaitez-vous commander ?"

        return {
            "type": "CATALOGUE",
            "message": response,
            "products": products,
        }