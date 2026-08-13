class FAQService:

    def answer(self, message):

        text = message.lower()

        faq = {

            "bonjour":
                "👋 Bonjour ! Bienvenue chez Polyraaga.",

            "salut":
                "👋 Salut ! Comment puis-je vous aider ?",

            "livraison":
                "🚚 Nous livrons dans plusieurs villes. Indiquez votre localisation.",

            "paiement":
                "💳 Nous acceptons Mobile Money et d'autres moyens de paiement.",

            "contact":
                "📞 Un conseiller Polyraaga peut vous répondre rapidement.",

        }

        for keyword, answer in faq.items():

            if keyword in text:

                return {
                    "type": "FAQ",
                    "message": answer
                }

        return {
            "type": "FAQ",
            "message": (
                "Je n'ai pas compris votre demande. "
                "Pouvez-vous la reformuler ?"
            )
        }