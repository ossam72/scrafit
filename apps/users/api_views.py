from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth import get_user_model
from .models import User
from .serializers import UserSerializer, RegisterSerializer

UserModel = get_user_model()


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Permet la connexion JWT soit par email, soit par nom d'utilisateur.
    """
    def validate(self, attrs):
        username_or_email = attrs.get('username', '').strip()
        if username_or_email:
            if '@' in username_or_email or not UserModel.objects.filter(username=username_or_email).exists():
                matched_user = UserModel.objects.filter(email__iexact=username_or_email).first()
                if matched_user:
                    attrs['username'] = matched_user.username

        data = super().validate(attrs)
        user = self.user
        data['user'] = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'role': getattr(user, 'role', 'buyer'),
            'shop_name': getattr(user, 'shop_name', ''),
            'is_verified': getattr(user, 'is_verified', False),
        }
        return data


class EmailTokenObtainPairView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class LocationUpdateView(APIView):
    """API pour mettre à jour la géolocalisation de l'utilisateur."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        lat = request.data.get('latitude')
        lng = request.data.get('longitude')

        if not lat or not lng:
            return Response(
                {'error': 'Latitude et longitude requises'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user.latitude = float(lat)
            user.longitude = float(lng)
            user.location_updated = timezone.now()
            user.save(update_fields=['latitude', 'longitude', 'location_updated'])

            # Mettre à jour aussi la session
            request.session['user_latitude'] = float(lat)
            request.session['user_longitude'] = float(lng)

            return Response({
                'success': True,
                'message': 'Localisation mise à jour',
                'latitude': user.latitude,
                'longitude': user.longitude
            })

        except (ValueError, TypeError):
            return Response(
                {'error': 'Coordonnées invalides'},
                status=status.HTTP_400_BAD_REQUEST
            )
