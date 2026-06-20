import random
import jwt
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import ValidationError

from .models import PasswordResetRequest

User = get_user_model()

RESET_CODE_EXPIRE_MINUTES = 5         # Kod amal qilish muddati (daqiqa)
RESET_TOKEN_EXPIRE_MINUTES = 5        # Yangi parol kiritish uchun token muddati
RESET_REQUEST_COOLDOWN_MINUTES = 2    # Qayta kod so'rash orasidagi kutish

class AuthService:
    @staticmethod
    def get_tokens_for_user(user):
        refresh = RefreshToken.for_user(user)
        return {"access": str(refresh.access_token), "refresh": str(refresh)}

    @staticmethod
    def logout(refresh_str: str):
        if not refresh_str:
            raise ValidationError({"refresh": "Refresh token kiritish majburiy."})
        try:
            token = RefreshToken(refresh_str)
            token.blacklist()
        except Exception:
            raise ValidationError({"refresh": "Token noto'g'ri yoki allaqachon bekor qilingan."})

class PasswordResetService:
    @staticmethod
    def _send_reset_code_email(email: str, code: str) -> None:
        subject = "Trading Musobaqa — Parolni tiklash kodi"
        message = f"Parolni tiklash kodingiz: {code}\n\nKod {RESET_CODE_EXPIRE_MINUTES} daqiqa amal qiladi.\n\nAgar siz bu so'rovni yubormagan bo'lsangiz, bu xatni e'tiborsiz qoldiring."
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [email],
            fail_silently=False,
        )

    @staticmethod
    def request_reset_code(email: str) -> str:
        now = timezone.now()
        user = User.objects.filter(email=email).first()

        if user:
            cooldown_until = now - timedelta(minutes=RESET_REQUEST_COOLDOWN_MINUTES)
            if PasswordResetRequest.objects.filter(user=user, created_at__gt=cooldown_until).exists():
                raise ValidationError({"email": "Yangi kodni qisqa vaqt ichida so'rab yubordingiz. 2 daqiqadan keyin qayta urinib ko'ring."})
            
            PasswordResetRequest.objects.filter(expires_at__lt=now).delete()
            code = str(random.randint(100000, 999999))
            PasswordResetRequest.objects.create(
                user=user,
                code_hash=make_password(code),
                expires_at=now + timedelta(minutes=RESET_CODE_EXPIRE_MINUTES),
            )
            PasswordResetService._send_reset_code_email(email, code)

            exp_dt = now + timedelta(minutes=RESET_CODE_EXPIRE_MINUTES)
            exp = int(exp_dt.timestamp())
            verify_token = jwt.encode(
                {"user_id": user.id, "type": "password_verify", "exp": exp},
                settings.SECRET_KEY,
                algorithm="HS256",
            )
            if hasattr(verify_token, "decode"):
                verify_token = verify_token.decode("utf-8")
            return verify_token
        return None

    @staticmethod
    def verify_reset_code(verify_token: str, code: str) -> str:
        try:
            payload = jwt.decode(verify_token, settings.SECRET_KEY, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            raise ValidationError({"verify_token": "Token muddati tugagan. Qaytadan kod so'rang."})
        except jwt.InvalidTokenError:
            raise ValidationError({"verify_token": "Token noto'g'ri."})

        if payload.get("type") != "password_verify":
             raise ValidationError({"verify_token": "Token turi noto'g'ri."})

        user_id = payload.get("user_id")
        user = User.objects.filter(id=user_id).first()
        if not user:
            raise ValidationError({"verify_token": "Foydalanuvchi topilmadi."})

        now = timezone.now()
        reset = PasswordResetRequest.objects.filter(user=user, expires_at__gt=now).order_by("-created_at").first()
        
        if not reset:
            raise ValidationError({"code": "Kod muddati tugagan yoki noto'g'ri. Yangi kod so'rab yuboring."})
        
        if not check_password(code, reset.code_hash):
            raise ValidationError({"code": "Kod noto'g'ri. Qayta kod so'rab yuboring."})

        exp_dt = timezone.now() + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES)
        exp = int(exp_dt.timestamp())
        reset_token = jwt.encode(
            {"user_id": user.id, "type": "password_reset", "exp": exp},
            settings.SECRET_KEY,
            algorithm="HS256",
        )
        if hasattr(reset_token, "decode"):
            reset_token = reset_token.decode("utf-8")
            
        PasswordResetRequest.objects.filter(user=user).delete()
        return reset_token

    @staticmethod
    def reset_password(reset_token: str, new_password: str):
        try:
            payload = jwt.decode(reset_token, settings.SECRET_KEY, algorithms=["HS256"])
        except jwt.InvalidTokenError:
            raise ValidationError({"reset_token": "Token noto'g'ri yoki muddati tugagan. Kodni qayta tekshiring yoka yangi kod so'rab yuboring."})
        
        if payload.get("type") != "password_reset":
            raise ValidationError({"reset_token": "Token noto'g'ri."})

        user = User.objects.filter(pk=payload["user_id"]).first()
        if not user:
            raise ValidationError({"reset_token": "Foydalanuvchi topilmadi."})

        user.set_password(new_password)
        user.save(update_fields=["password"])
        PasswordResetRequest.objects.filter(user=user).delete()
