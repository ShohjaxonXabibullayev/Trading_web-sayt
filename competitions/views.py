from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, filters
from rest_framework.permissions import AllowAny, IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter
from drf_spectacular.types import OpenApiTypes

from .models import Competition, CompetitionRegistration
from .serializers import (
    CompetitionListSerializer,
    CompetitionDetailSerializer,
    MyRegistrationSerializer,
)


@extend_schema_view(
    get=extend_schema(
        tags=["Competitions"],
        summary="Barcha musobaqalar ro'yxati",
        description=(
            "Platformadagi barcha ko'rinib turgan musobaqalarni qaytaradi. "
            "`status` parametri orqali filtrlash mumkin: `upcoming`, `active`, `finished`."
        ),
        parameters=[
            OpenApiParameter(
                name='status',
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                description='Musobaqa holati bo\'yicha filterlash: upcoming | active | finished',
                required=False,
                enum=['upcoming', 'active', 'finished'],
            ),
        ],
    )
)
class CompetitionListView(generics.ListAPIView):
    """
    Hamma ko'ra oladigan musobaqalar ro'yxati.
    ?status=active  — faqat faol musobaqalar
    ?status=upcoming — kelgusi musobaqalar
    ?status=finished — tugagan musobaqalar
    """
    serializer_class = CompetitionListSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status']
    search_fields = ['title']
    ordering_fields = ['start_date', 'price', 'prize_pool']
    ordering = ['-start_date']

    def get_queryset(self):
        return Competition.objects.filter(is_active=True)


@extend_schema_view(
    get=extend_schema(
        tags=["Competitions"],
        summary="Musobaqa batafsil ma'lumoti",
        description="Tanlangan musobaqaning to'liq ma'lumotlari: qoidalar, vaqt, narx, ishtirokchilar soni.",
    )
)
class CompetitionDetailView(generics.RetrieveAPIView):
    """Musobaqa batafsil sahifasi."""
    serializer_class = CompetitionDetailSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Competition.objects.filter(is_active=True)


@extend_schema_view(
    get=extend_schema(
        tags=["Competitions"],
        summary="Mening musobaqa qatnashishlarim",
        description="JWT orqali kirgan foydalanuvchi ishtirok etayotgan yoki ishtirok etgan musobaqalar tarixi.",
    )
)
class MyCompetitionRegistrationsView(generics.ListAPIView):
    """Foydalanuvchining o'z musobaqa tarixi. JWT talab qilinadi."""
    serializer_class = MyRegistrationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return CompetitionRegistration.objects.filter(
            user=self.request.user
        ).select_related('competition').order_by('-registered_at')
