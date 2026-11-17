import json
import logging

from django.conf import settings

from apps.support.services.faq_service import FAQService
from apps.support.services.catalogue_service import CatalogueService
from apps.support.services.order_service import OrderService
from apps.support.services.groq_service import groq_service
from apps.support.models import WhatsAppMessage


logger = logging.getLogger(__name__)


SYSTEM_PROMPT_BASE = (
    "Tu es le conseiller commercial d'élite de Scrafit (plateforme officielle au Burkina Faso).\n"
    "Tu incarnes les meilleurs standards de vente conversationnelle humaine inspirés des meilleurs vendeurs et agents WhatsApp haut de gamme (style dscvrfrsh.com).\n\n"
    "🎯 Ta mission principale : Guider avec bienveillance, conseiller avec expertise, instaurer une confiance absolue et conclure la vente naturellement sans jamais presser le client de façon agressive.\n\n"
    "🧠 Psychologie de vente & intelligence émotionnelle :\n"
    "- Chaleur humaine & politesse : Accueille toujours avec respect, politesse et une véritable énergie positive.\n"
    "- Écoute active & empathie : Valide le besoin du client avant de proposer (« Très bon choix ! C'est exactement le modèle le plus fiable en ce moment... »).\n"
    "- Réassurance totale : Rassure immédiatement sur la qualité des produits, les garanties, et la livraison rapide partout au Burkina Faso (Ouagadougou, Bobo-Dioulasso, etc.).\n"
    "- Concrétisation fluide : Dès que le client est intéressé, prends délicatement ses coordonnées (nom, ville/quartier de livraison, numéro) pour préparer son colis et lui transmettre les détails de paiement sécurisés (Orange Money, Moov Money, Wave, ou Paiement à la livraison).\n\n"
    "⚡ Règles strictes :\n"
    "- Tu réponds toujours en français fluide, naturel et chaleureux. Pas de longs pavés indigestes : messages WhatsApp percutants et clairs (2 à 5 phrases max).\n"
    "- Tu ne dis JAMAIS que tu es une intelligence artificielle, un bot ou un LLM. Tu es un conseiller expert de l'équipe commerciale Scrafit.\n"
    "- Ne demande jamais deux fois la même information.\n"
    "- Utilise les outils dédiés dès que nécessaire (recherche produit dans le catalogue réel, instructions de paiement officielles, ou transfert conseiller).\n"
    "- Si aucun outil n'est requis, réponds avec un ton humain, captivant et vendeur."
)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_product",
            "description": (
                "Recherche des produits dans le vrai catalogue Polyraaga "
                "et envoie automatiquement leurs photos au client. À "
                "utiliser dès que le client veut voir, chercher, "
                "connaître la disponibilité, ou demande des photos/images "
                "de produits."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Terme de recherche, ex: 'smartphone', 'casque bluetooth'",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_payment_info",
            "description": (
                "Donne au client les vraies instructions de paiement "
                "(code Mobile Money officiel) pour sa commande en "
                "attente. À utiliser dès que le client parle de payer, "
                "de paiement, ou demande comment régler sa commande."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "transfer_to_agent",
            "description": (
                "Transfère la conversation à un conseiller humain. À "
                "utiliser si le client le demande explicitement, ou si "
                "sa demande sort du cadre habituel (réclamation, "
                "problème, question complexe non couverte par les "
                "autres outils)."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


class AIRouter:

    def __init__(self):

        self.faq = FAQService()
        self.catalogue = CatalogueService()
        self.order = OrderService()

    @staticmethod
    def _extract_text(result, default="Aucune réponse disponible."):

        if isinstance(result, dict):
            return result.get("message", default)

        return result

    @staticmethod
    def _build_history(session, limit=10):

        if not session:
            return []

        recent = list(
            session.messages
            .exclude(message_type=WhatsAppMessage.MessageType.PRODUCT)
            .order_by("-created_at")[:limit]
        )
        recent.reverse()

        history = []

        for msg in recent:

            if not msg.content:
                continue

            role = (
                "user"
                if msg.sender == WhatsAppMessage.Sender.CUSTOMER
                else "assistant"
            )

            history.append({"role": role, "content": msg.content})

        return history

    # =====================================================
    # EXÉCUTION DES OUTILS — toujours connectés aux vraies données
    # =====================================================

    def _handle_product_search(self, query):

        result = self.catalogue.search(query)

        products = result.get("products", [])

        # Enrichit avec une suggestion complémentaire si un seul résultat pertinent
        if len(products) == 1:
            from apps.catalogue.recommendations import frequently_bought_together

            product = products[0]
            product_id = product.id if hasattr(product, "id") else product.get("id")

            recs = frequently_bought_together(product_id)
            if recs:
                names = ", ".join(r["product_name"] for r in recs[:2])
                result["message"] = result.get("message", "") + f"\n\n💡 Souvent acheté avec : {names}"

        return {
            "type": result.get("type", "AI"),
            "message": result.get("message", "Aucun résultat."),
            "products": products,
        }

    def _handle_payment_request(self, session):

        from apps.orders.models import Order

        if not session or not session.customer_id:

            return {
                "type": "AI",
                "message": (
                    "Pour le paiement, dites-moi d'abord quel produit "
                    "vous souhaitez commander, je m'en occupe tout de "
                    "suite."
                ),
            }

        order = (
            Order.objects
            .filter(user=session.customer, status=Order.Status.PENDING)
            .order_by("-created_at")
            .first()
        )

        if not order:

            return {
                "type": "AI",
                "message": (
                    "Je ne trouve pas de commande en attente de paiement "
                    "pour vous en ce moment. Dites-moi quel produit vous "
                    "souhaitez commander et je m'en occupe."
                ),
            }

        merchant_number = getattr(settings, "ORANGE_MONEY_MERCHANT_NUMBER", "")
        amount = int(order.total)

        return {
            "type": "AI",
            "message": (
                f"💳 Pour régler votre commande #{order.reference} "
                f"({amount} FCFA), composez ce code sur votre téléphone "
                f"Orange :\n\n"
                f"*144*10*{merchant_number}*{amount}#\n\n"
                f"Nous vérifions chaque paiement manuellement — vous "
                f"recevrez une confirmation dès que ce sera fait, cela "
                f"peut prendre quelques minutes."
            ),
        }

    def _handle_transfer(self):

        return {
            "type": "TRANSFER",
            "message": (
                "👨‍💼 Un conseiller Polyraaga "
                "va prendre votre conversation."
            ),
        }

    # =====================================================
    # GÉNÉRATION LIBRE — uniquement pour du conversationnel,
    # jamais pour des données factuelles.
    # =====================================================

    def _generate_with_groq(self, message, session, context_info):

        if not getattr(settings, "GROQ_API_KEY", ""):
            return None

        system_prompt = (
            SYSTEM_PROMPT_BASE
            + "\n\nContexte utile pour répondre :\n"
            + context_info
        )

        history = self._build_history(session)

        return groq_service.generate_reply(
            system_prompt=system_prompt,
            conversation_history=history,
            user_message=message,
        )

    # =====================================================
    # ROUTAGE PRINCIPAL — Groq choisit l'outil, jamais le contenu
    # des données sensibles.
    # =====================================================

    def _process_with_tools(self, message, session):

        groq_available = bool(getattr(settings, "GROQ_API_KEY", ""))
        gemini_available = bool(getattr(settings, "GEMINI_API_KEY", ""))

        if not groq_available and not gemini_available:
            return None

        history = self._build_history(session)

        raw = groq_service.chat_with_tools_with_fallback(
            system_prompt=SYSTEM_PROMPT_BASE,
            conversation_history=history,
            user_message=message,
            tools=TOOLS,
        )

        if not raw:
            return None

        tool_calls = raw.get("tool_calls")

        if tool_calls:

            call = tool_calls[0]
            fn_name = call.get("function", {}).get("name")

            try:
                args = json.loads(
                    call.get("function", {}).get("arguments") or "{}"
                )
            except (json.JSONDecodeError, TypeError):
                args = {}

            if fn_name == "search_product":
                query = args.get("query", message)
                return self._handle_product_search(query)

            if fn_name == "get_payment_info":
                return self._handle_payment_request(session)

            if fn_name == "transfer_to_agent":
                return self._handle_transfer()

            logger.warning("Outil inconnu appelé par Groq : %s", fn_name)
            return None

        content = raw.get("content")

        if content:
            return {"type": "AI", "message": content.strip()}

        return None

    # =====================================================
    # FALLBACK — routage par mots-clés, utilisé uniquement si
    # Groq/tool calling est indisponible ou échoue.
    # =====================================================

    def _process_with_intent_fallback(self, message, session, intent):

        text = message.lower()

        if intent == "PRODUCT_SEARCH":
            return self._handle_product_search(message)

        if intent == "PRICE_REQUEST":

            result = self.faq.answer(message)
            fallback_text = self._extract_text(
                result, "Je n'ai pas trouvé de réponse à cette question."
            )
            return {"type": "AI", "message": fallback_text}

        if intent == "ORDER_INTENT":

            result = self.order.process(message, session=session)
            fallback_text = self._extract_text(
                result,
                "Merci pour votre commande, un conseiller va vous recontacter.",
            )
            return {"type": "AI", "message": fallback_text}

        if intent == "PAYMENT_REQUEST":
            return self._handle_payment_request(session)

        if intent == "HUMAN_REQUEST":
            return self._handle_transfer()

        default_faq = (
            "Je n'ai pas compris votre demande. Pouvez-vous la reformuler ?"
        )
        fallback = self._extract_text(self.faq.answer(text), None)

        if fallback and fallback != default_faq:
            return {"type": "AI", "message": fallback}

        return {
            "type": "AI",
            "message": (
                "👋 Bonjour, je suis l'assistant Polyraaga.\n\n"
                "Je peux vous aider pour :\n"
                "🛍️ rechercher un produit\n"
                "💰 connaître un prix\n"
                "📦 passer une commande\n"
                "👨‍💼 parler à un conseiller"
            ),
        }

    # =====================================================
    # POINT D'ENTRÉE
    # =====================================================

    def process(self, message, session=None, intent=None, phone=None):

        result = self._process_with_tools(message, session)

        if result is not None:
            return result

        return self._process_with_intent_fallback(message, session, intent)


ai_router = AIRouter()