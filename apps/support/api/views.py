from django.conf import settings
from django.contrib.auth import get_user_model

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser


from apps.support.models import (
    WhatsAppSession,
    WhatsAppMessage,
    AgentAssignment,
)

from .serializers import (
    WhatsAppSessionSerializer,
    AssignAgentSerializer,
)

from apps.support.services.whatsapp_service import WhatsAppService
from apps.support.services.ai_router import AIRouter
from apps.support.services.intent_service import IntentService
from apps.support.services.analytics_service import AnalyticsService


User = get_user_model()


class SessionListAPIView(APIView):

    def get(self, request):

        sessions = (
    WhatsAppSession.objects
    .select_related("assigned_agent")
    .all()
    .order_by("-last_message_at")
)

        serializer = WhatsAppSessionSerializer(
            sessions,
            many=True
        )

        return Response(
            serializer.data
        )



class MessageDetailAPIView(APIView):

    def get(self, request, pk):

        messages = (
            WhatsAppMessage.objects
            .filter(
                session_id=pk
            )
            .order_by(
                "created_at"
            )
        )

        return Response(
            list(
                messages.values()
            )
        )



class AssignAgentAPIView(APIView):

    def post(self, request):

        serializer = AssignAgentSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )


        session = WhatsAppSession.objects.get(
            id=serializer.validated_data["session_id"]
        )


        agent = User.objects.get(
            id=serializer.validated_data["agent_id"]
        )


        session.assigned_agent = agent

        session.status = (
            WhatsAppSession.Status.HUMAN_HANDLING
        )

        session.save()


        AgentAssignment.objects.create(
            session=session,
            agent=agent
        )


        return Response(
            {
                "status": "success",
                "message":
                    "Agent Polyraaga assigné."
            }
        )



class WhatsAppWebhookAPIView(APIView):

    authentication_classes = []

    permission_classes = []


    def __init__(self, **kwargs):

        super().__init__(**kwargs)

        self.whatsapp_service = WhatsAppService()

        self.router = AIRouter()

        self.intent_service = IntentService()

        self.analytics_service = AnalyticsService()



    def get(self, request):

        verify_token = request.GET.get(
            "hub.verify_token"
        )

        challenge = request.GET.get(
            "hub.challenge"
        )


        if (
            verify_token
            ==
            settings.WHATSAPP_VERIFY_TOKEN
        ):

            return Response(
                challenge
            )


        return Response(
            {
                "error":
                "Invalid verify token"
            },
            status=status.HTTP_403_FORBIDDEN
        )



    def post(self, request):

        try:

            value = (
                request.data
                .get("entry", [{}])[0]
                .get("changes", [{}])[0]
                .get("value", {})
            )


            messages = value.get(
                "messages",
                []
            )


            if not messages:

                return Response(
                    {
                        "status":
                        "ignored"
                    }
                )


            message = messages[0]


            if message.get("type") != "text":

                return Response(
                    {
                        "status":
                        "unsupported_message"
                    }
                )



            phone = message["from"]

            text = (
                message["text"]["body"]
                .strip()
            )



            contacts = value.get(
                "contacts",
                []
            )


            contact_name = ""


            if contacts:

                contact_name = (
                    contacts[0]
                    .get(
                        "profile",
                        {}
                    )
                    .get(
                        "name",
                        ""
                    )
                )



            # ======================
            # SESSION
            # ======================

            session = (
                self.whatsapp_service
                .get_or_create_session(
                    phone_number=phone,
                    name=contact_name
                )
            )



            # ======================
            # MESSAGE CLIENT
            # ======================

            self.whatsapp_service.save_message(
                session=session,
                content=text,
                sender="CUSTOMER",
                direction="INCOMING"
            )



            # ======================
            # INTENTION
            # ======================

            intent_obj = (
                self.intent_service
                .save_intent(
                    session,
                    text
                )
            )


            detected_intent = None


            if intent_obj:

                detected_intent = (
                    intent_obj.intent
                )



            self.analytics_service.update_analytics(
                session,
                detected_intent
            )



            # ======================
            # IA ROUTER
            # ======================

            ai_response = (
                self.router.process(
                    message=text,
                    intent=detected_intent,
                    phone=phone
                )
            )


            reply = (
                ai_response.get(
                    "message"
                )
                if isinstance(
                    ai_response,
                    dict
                )
                else str(ai_response)
            )



            # ======================
            # REPONSE IA
            # ======================

            self.whatsapp_service.save_message(
                session=session,
                content=reply,
                sender="AI",
                direction="OUTGOING"
            )



            self.whatsapp_service.send_message(
                phone_number=phone,
                message=reply
            )


            return Response(
                {
                    "status":
                    "received"
                },
                status=status.HTTP_200_OK
            )



        except Exception as e:

            return Response(
                {
                    "status": "error",
                    "message": str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )



class SendAgentMessageAPIView(APIView):
    """
    Message envoyé manuellement par un agent Polyraaga.
    """

    def post(self, request):

        session_id = request.data.get(
            "session_id"
        )

        message = request.data.get(
            "message"
        )


        if not session_id or not message:

            return Response(
                {
                    "error":
                    "session_id et message obligatoires"
                },
                status=status.HTTP_400_BAD_REQUEST
            )


        try:

            session = WhatsAppSession.objects.get(
                id=session_id
            )


        except WhatsAppSession.DoesNotExist:

            return Response(
                {
                    "error":
                    "Session introuvable"
                },
                status=status.HTTP_404_NOT_FOUND
            )


        whatsapp_service = WhatsAppService()


        whatsapp_service.save_message(
            session=session,
            content=message,
            sender="AGENT",
            direction="OUTGOING"
        )


        whatsapp_service.send_message(
          phone_number=session.client_phone,
    message=message
)


        return Response(
            {
                "status": "success",
                "message":
                "Message envoyé au client."
            }
        )
        
        
        # =====================================================
# ENVOI MÉDIA — Agent -> Client
# =====================================================



class SendAgentMediaAPIView(APIView):
    """
    Envoi d'un média (photo, vidéo, audio, document) par un agent.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):

        session_id = request.data.get("session_id")
        caption = request.data.get("caption", "")
        file_obj = request.FILES.get("file")

        if not session_id or not file_obj:

            return Response(
                {"error": "session_id et file obligatoires"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:

            session = WhatsAppSession.objects.get(id=session_id)

        except WhatsAppSession.DoesNotExist:

            return Response(
                {"error": "Session introuvable"},
                status=status.HTTP_404_NOT_FOUND
            )

        whatsapp_service = WhatsAppService()

        result = whatsapp_service.send_media_message(
            session=session,
            file_obj=file_obj,
            caption=caption,
        )

        if not result.get("success"):

            return Response(
                {"error": result.get("error", "Erreur envoi média.")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response(
            {
                "status": "success",
                "media_url": result.get("media_url"),
                "message_type": result.get("message_type"),
            }
        )
        
        
        # =====================================================
# ENVOI FICHE PRODUIT — Catalogue -> Client
# =====================================================

from apps.catalogue.models import Product


class SendProductCardAPIView(APIView):
    """
    Envoi d'une fiche produit du catalogue dans une conversation.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):

        session_id = request.data.get("session_id")
        product_id = request.data.get("product_id")

        if not session_id or not product_id:

            return Response(
                {"error": "session_id et product_id obligatoires"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:

            session = WhatsAppSession.objects.get(id=session_id)

        except WhatsAppSession.DoesNotExist:

            return Response(
                {"error": "Session introuvable"},
                status=status.HTTP_404_NOT_FOUND
            )

        try:

            product = Product.objects.get(id=product_id)

        except Product.DoesNotExist:

            return Response(
                {"error": "Produit introuvable"},
                status=status.HTTP_404_NOT_FOUND
            )

        whatsapp_service = WhatsAppService()

        result = whatsapp_service.send_product_card(
            session=session,
            product=product,
        )

        if not result.get("success"):

            return Response(
                {"error": result.get("error", "Erreur envoi fiche produit.")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response(
            {
                "status": "success",
                "media_url": result.get("media_url"),
            }
        )
        
        
        # =====================================================
# CRÉATION DE COMMANDE — Chat -> Commande réelle
# =====================================================

from apps.orders.models import Order, OrderItem
from apps.orders.serializers import OrderSerializer
from apps.orders.views import _calculate_delivery_fee


class CreateOrderFromChatAPIView(APIView):
    """
    Crée une vraie commande depuis la conversation WhatsApp. Supporte un
    panier multi-produits, avec ou sans variante, via `items`:
        items: [{"product_id": "...", "variant_id": "..." | None, "quantity": 2}, ...]
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):

        session_id = request.data.get("session_id")
        delivery_name = request.data.get("delivery_name", "").strip()
        delivery_phone = request.data.get("delivery_phone", "").strip()
        delivery_street = request.data.get("delivery_street", "").strip()
        delivery_city = request.data.get("delivery_city", "Ouagadougou").strip()
        notes = request.data.get("notes", "")
        payment_method = request.data.get("payment_method", Order.PaymentMethod.ORANGE_MONEY_MANUAL)

        raw_items = request.data.get("items")

        if raw_items:
            items_input = raw_items
        else:
            product_id = request.data.get("product_id")
            quantity = request.data.get("quantity", 1)
            variant_id = request.data.get("variant_id")
            items_input = [{"product_id": product_id, "variant_id": variant_id, "quantity": quantity}] if product_id else []

        if not all([session_id, delivery_name, delivery_phone, delivery_street]) or not items_input:
            return Response(
                {"error": "session_id, delivery_name, delivery_phone, delivery_street et au moins un article sont obligatoires."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if payment_method not in Order.PaymentMethod.values:
            return Response({"error": "Moyen de paiement invalide."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            session = WhatsAppSession.objects.get(id=session_id)
        except WhatsAppSession.DoesNotExist:
            return Response({"error": "Session introuvable."}, status=status.HTTP_404_NOT_FOUND)

        if not session.customer_id:
            return Response({"error": "Aucun compte client lié à cette session."}, status=status.HTTP_400_BAD_REQUEST)

        resolved_items = []

        for raw in items_input:
            product_id = raw.get("product_id")
            variant_id = raw.get("variant_id")

            try:
                quantity = int(raw.get("quantity", 1))
            except (TypeError, ValueError):
                return Response({"error": "Quantité invalide."}, status=status.HTTP_400_BAD_REQUEST)

            if quantity < 1:
                return Response({"error": "Quantité invalide."}, status=status.HTTP_400_BAD_REQUEST)

            try:
                product = Product.objects.get(id=product_id)
            except Product.DoesNotExist:
                return Response({"error": f"Produit introuvable (id={product_id})."}, status=status.HTTP_404_NOT_FOUND)

            variant = None
            if variant_id:
                try:
                    variant = product.variants.get(id=variant_id)
                except Exception:
                    return Response({"error": "Variante introuvable."}, status=status.HTTP_404_NOT_FOUND)

                if variant.stock < quantity:
                    return Response(
                        {"error": f"Stock insuffisant pour \"{product.name} — {variant.display_attributes}\" (disponible : {variant.stock})."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            else:
                if product.has_variants:
                    return Response(
                        {"error": f"\"{product.name}\" nécessite le choix d'une variante."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if product.stock < quantity:
                    return Response(
                        {"error": f"Stock insuffisant pour \"{product.name}\" (disponible : {product.stock})."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            resolved_items.append({"product": product, "variant": variant, "quantity": quantity})

        delivery_fee = _calculate_delivery_fee(delivery_city)

        if payment_method == Order.PaymentMethod.CASH_ON_DELIVERY:
            delivery_fee += getattr(settings, "COD_COMMISSION_FCFA", 200)

        def unit_price(item):
            return item["variant"].price if item["variant"] else item["product"].price

        subtotal = sum(unit_price(item) * item["quantity"] for item in resolved_items)
        total = subtotal + delivery_fee

        order = Order.objects.create(
            user=session.customer,
            delivery_name=delivery_name,
            delivery_phone=delivery_phone,
            delivery_street=delivery_street,
            delivery_city=delivery_city,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total=total,
            notes=notes,
            payment_method=payment_method,
        )

        for item in resolved_items:
            product = item["product"]
            variant = item["variant"]
            quantity = item["quantity"]

            label = product.name if not variant else f"{product.name} — {variant.display_attributes}"
            sku = product.sku if not variant else variant.sku

            OrderItem.objects.create(
                order=order,
                product_id=product.id,
                product_name=label,
                product_sku=sku,
                unit_price=unit_price(item),
                quantity=quantity,
            )

            if variant:
                type(variant).objects.filter(pk=variant.pk).update(stock=variant.stock - quantity)
            else:
                Product.objects.filter(pk=product.pk).update(stock=product.stock - quantity)

        whatsapp_service = WhatsAppService()
        merchant_number = getattr(settings, "ORANGE_MONEY_MERCHANT_NUMBER", "")

        if payment_method == Order.PaymentMethod.CASH_ON_DELIVERY:
            payment_instructions = (
                f"📦 Vous avez choisi le paiement à la livraison.\n"
                f"Vous réglerez {int(total)} FCFA en espèces à la réception "
                f"(frais de {getattr(settings, 'COD_COMMISSION_FCFA', 200)} FCFA inclus)."
            )
        else:
            payment_instructions = (
                f"💳 Pour finaliser, composez ce code sur votre téléphone Orange :\n\n"
                f"*144*10*{merchant_number}*{int(total)}#\n\n"
                f"Dès réception, votre commande sera confirmée par un conseiller."
            )

        items_lines = "\n".join(
            f"🛍️ {item['quantity']}x {item['product'].name}" +
            (f" ({item['variant'].display_attributes})" if item["variant"] else "")
            for item in resolved_items
        )

        confirmation_text = (
            f"✅ Votre commande #{order.reference} est enregistrée !\n\n"
            f"{items_lines}\n"
            f"💰 Total : {int(total)} FCFA (livraison incluse)\n"
            f"📍 Livraison : {delivery_street}, {delivery_city}\n\n"
            f"{payment_instructions}"
        )

        whatsapp_service.save_message(session=session, content=confirmation_text, sender="AGENT", direction="OUTGOING")
        whatsapp_service.send_message(phone_number=session.client_phone, message=confirmation_text)

        return Response(
            {"status": "success", "order": OrderSerializer(order).data},
            status=status.HTTP_201_CREATED,
        )