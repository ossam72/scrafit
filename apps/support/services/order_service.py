from apps.support.models import WhatsAppMessage


class OrderService:
    """
    Prépare la prise de commande. Si un produit a déjà été partagé dans
    la conversation (fiche produit envoyée), on ne le redemande pas.
    """

    def process(self, message, session=None):

        product_name = None

        if session:

            last_product_msg = (
                session.messages
                .filter(message_type=WhatsAppMessage.MessageType.PRODUCT)
                .order_by("-created_at")
                .first()
            )

            if last_product_msg and last_product_msg.related_product_id:

                from apps.catalogue.models import Product

                product = Product.objects.filter(
                    id=last_product_msg.related_product_id
                ).first()

                if product:
                    product_name = product.name

        return {
            "type": "ORDER",
            "product_name": product_name,
            "message": self._build_message(product_name),
        }

    def _build_message(self, product_name):

        if product_name:

            return (
                f"🛒 Parfait, pour finaliser votre commande de "
                f"\"{product_name}\", envoyez-moi :\n\n"
                "• Votre nom\n"
                "• Votre numéro\n"
                "• Votre adresse de livraison\n\n"
                "Un conseiller Polyraaga confirmera votre commande."
            )

        return (
            "🛒 Merci pour votre intérêt.\n\n"
            "Veuillez envoyer :\n"
            "• Votre nom\n"
            "• Votre numéro\n"
            "• Votre adresse\n"
            "• Le produit souhaité\n\n"
            "Un conseiller Polyraaga finalisera votre commande."
        )