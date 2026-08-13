from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from apps.support.services.ai_router import AIRouter


class ChatAPIView(APIView):

    permission_classes = [
        AllowAny
    ]

    def post(self, request):

        message = request.data.get(
            "message"
        )

        intent = request.data.get(
            "intent"
        )


        if not message:

            return Response(
                {
                    "error": "Message obligatoire"
                },
                status=400
            )


        router = AIRouter()


        result = router.process(
            message,
            intent=intent
        )


        return Response(
            result
        )