class IntentDetector:

    @staticmethod
    def detect(text):

        text = text.lower()

        intents = {

            "commande": [
                "acheter",
                "commande",
                "commander",
                "payer",
            ],

            "prix": [
                "prix",
                "combien",
                "coût",
            ],

            "livraison": [
                "livraison",
                "expédition",
                "transport",
            ],

            "catalogue": [
                "catalogue",
                "produit",
                "stock",
            ],

            "support": [
                "problème",
                "bug",
                "erreur",
                "aide",
            ],

        }

        for intent, words in intents.items():

            if any(word in text for word in words):
                return intent

        return "autre"