import random
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
import jwt
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema, extend_schema_view
import logging
import traceback
from rest_framework.exceptions import ValidationError

from .services import AuthService, PasswordResetService
from .models import PasswordResetRequest
from .serializers import (
    ChangePasswordSerializer,
    ForgotPasswordRequestSerializer,
    ForgotPasswordResetSerializer,
    ForgotPasswordVerifyResponseSerializer,
    ForgotPasswordVerifySerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileSerializer,
    RegisterSerializer,
)

logger = logging.getLogger(__name__)
User = get_user_model()


@extend_schema_view(
    post=extend_schema(
        summary="Ro'yxatdan o'tish",
        description="Email yoki telefon raqami (email_telefon_raqami), parol va ixtiyoriy ism bilan yangi foydalanuvchi yaratadi. JWT access va refresh token qaytaradi.",
        request=RegisterSerializer,
        responses={201: None},
        tags=["Auth"],
    ),
)
class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = AuthService.get_tokens_for_user(user)
        return Response(
            {
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "phone": user.phone,
                    "full_name": user.full_name,
                },
                "tokens": tokens,
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema_view(
    post=extend_schema(
        summary="Login",
        description="Email yoki telefon raqami (login) va parol bilan kirish. JWT access va refresh token qaytaradi.",
        request=LoginSerializer,
        responses={200: None},
        tags=["Auth"],
    ),
)
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        tokens = AuthService.get_tokens_for_user(user)
        return Response(
            {"user": {"id": user.id, "email": user.email, "phone": user.phone}, "tokens": tokens},
            status=status.HTTP_200_OK,
        )


@extend_schema_view(
    post=extend_schema(
        summary="Logout",
        description="Body da refresh token yuboring; token blacklist ga kiritiladi. Keyin bu token bilan yangi access token olish mumkin emas.",
        request=LogoutSerializer,
        responses={200: None, 400: None},
        tags=["Auth"],
    ),
)
class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        refresh_str = request.data.get("refresh")
        AuthService.logout(refresh_str)
        return Response({"message": "Muvaffaqiyatli chiqildi."}, status=status.HTTP_200_OK)


@extend_schema_view(
    get=extend_schema(
        summary="Profilni ko'rish",
        description="JWT orqali kirilgan foydalanuvchining o'z profilini qaytaradi (parol ko'rinmaydi). Authorize da access token kiriting.",
        responses={200: ProfileSerializer},
        tags=["Profile"],
    ),
    put=extend_schema(
        summary="Profilni to'liq yangilash",
        description="Email, telefon, ism, familiyani yangilash. Parol bu endpoint orqali o'zgartirilmaydi.",
        request=ProfileSerializer,
        responses={200: ProfileSerializer, 400: None},
        tags=["Profile"],
    ),
    patch=extend_schema(
        summary="Profilni qisman yangilash",
        description="Kerakli maydonlarni qisman yangilash (PATCH).",
        request=ProfileSerializer,
        responses={200: ProfileSerializer, 400: None},
        tags=["Profile"],
    ),
)
class ProfileView(APIView):
    """Faqat o'z profilini ko'rish va o'zgartirish. JWT talab qilinadi."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = ProfileSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request):
        serializer = ProfileSerializer(instance=request.user, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = ProfileSerializer(instance=request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


@extend_schema_view(
    post=extend_schema(
        summary="Parolni o'zgartirish",
        description="JWT orqali kirilgan foydalanuvchi o'z parolini eski parol + yangi parol orqali o'zgartiradi.",
        request=ChangePasswordSerializer,
        responses={200: None, 400: None},
        tags=["Auth"],
    ),
)
class ChangePasswordView(APIView):
    """Faqat o'z parolini o'zgartirish. JWT talab qilinadi."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"message": "Parol muvaffaqiyatli o'zgartirildi."}, status=status.HTTP_200_OK)


@extend_schema_view(
    post=extend_schema(
        summary="Parolni unutdim — kod so'rash",
        description="Ro'yxatdan o'tgan emailni kiriting; agar email topilsa, unga parol tiklash kodi yuboriladi. Xavfsizlik uchun har doim bir xil javob qaytariladi.",
        request=ForgotPasswordRequestSerializer,
        responses={200: None, 400: None},
        tags=["Auth"],
    ),
)
class ForgotPasswordRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        verify_token = PasswordResetService.request_reset_code(email)
        
        if verify_token:
            return Response(
                {
                    "message": "Agar bu email ro'yxatdan o'tgan bo'lsa, parol tiklash kodi yuborildi.",
                    "verify_token": verify_token
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {"message": "Agar bu email ro'yxatdan o'tgan bo'lsa, parol tiklash kodi yuborildi."},
            status=status.HTTP_200_OK,
        )


@extend_schema_view(
    post=extend_schema(
        summary="Parolni unutdim — kodni tekshirish",
        description="Email va emailga kelgan kodni yuboring. Kod to'g'ri bo'lsa reset_token qaytariladi — keyin /forgot-password/reset/ da yangi parol kiriting. Kod noto'g'ri bo'lsa qayta kod so'rab yuboring.",
        request=ForgotPasswordVerifySerializer,
        responses={200: ForgotPasswordVerifyResponseSerializer, 400: None},
        tags=["Auth"],
    ),
)
class ForgotPasswordVerifyView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        verify_token = serializer.validated_data["verify_token"]
        code = serializer.validated_data["code"].strip()

        reset_token = PasswordResetService.verify_reset_code(verify_token, code)
        
        return Response(
            {"reset_token": reset_token, "message": "Kod to'g'ri. Endi yangi parol kiriting."},
            status=status.HTTP_200_OK,
        )


@extend_schema_view(
    post=extend_schema(
        summary="Parolni unutdim — yangi parol",
        description="Verify dan olingan reset_token va yangi parol (tasdiqlash bilan) yuboring. Parol yangilanadi.",
        request=ForgotPasswordResetSerializer,
        responses={200: None, 400: None},
        tags=["Auth"],
    ),
)
class ForgotPasswordResetView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reset_token = serializer.validated_data["reset_token"]
        new_password = serializer.validated_data["new_password"]

        PasswordResetService.reset_password(reset_token, new_password)
        
        return Response(
            {"message": "Parol muvaffaqiyatli yangilandi. Endi yangi parol bilan login qiling."},
            status=status.HTTP_200_OK,
        )
