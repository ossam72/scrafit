from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import PriceRecord, PriceTrend
from .serializers import PriceRecordSerializer, PriceTrendSerializer


class PriceRecordListCreate(generics.ListCreateAPIView):
    serializer_class = PriceRecordSerializer

    def get_queryset(self):
        qs = PriceRecord.objects.select_related('product', 'market').order_by('-recorded_at')
        product_id = self.request.query_params.get('product')
        market_id  = self.request.query_params.get('market')
        if product_id:
            qs = qs.filter(product_id=product_id)
        if market_id:
            qs = qs.filter(market_id=market_id)
        return qs[:100]


class PriceTrendList(generics.ListAPIView):
    serializer_class = PriceTrendSerializer

    def get_queryset(self):
        qs = PriceTrend.objects.select_related('product', 'market')
        period = self.request.query_params.get('period', 'daily')
        return qs.filter(period=period).order_by('-period_date')[:50]


class ReportPriceView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PriceRecordSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(recorded_by='user', agent=request.user if request.user.is_agent else None)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
