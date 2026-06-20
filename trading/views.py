from rest_framework import generics
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_spectacular.utils import extend_schema

from .models import Challenge, TradingAccount
from .serializers import ChallengeSerializer, TradingAccountSerializer


@extend_schema(
    tags=["Trading Challenges"],
    summary="Barcha faol musobaqa paketlarini ko'rish",
    description="Foydalanuvchilar sotib olishi mumkin bo'lgan challenge paketlar ro'yxatini qaytaradi."
)
class ChallengeListView(generics.ListAPIView):
    queryset = Challenge.objects.filter(is_active=True)
    serializer_class = ChallengeSerializer
    permission_classes = [AllowAny]


@extend_schema(
    tags=["Trading Accounts"],
    summary="Mening Trading akkauntlarim",
    description="Tizimga kirgan foydalanuvchining shaxsiy Mybox akkauntlari (login, password, server) ro'yxatini ko'rsatadi."
)
class UserTradingAccountListView(generics.ListAPIView):
    serializer_class = TradingAccountSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return TradingAccount.objects.filter(user=self.request.user).order_by('-created_at')
