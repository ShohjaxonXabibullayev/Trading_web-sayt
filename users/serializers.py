from django.contrib.auth import get_user_model
from rest_framework import serializers

from .validators import (
    IdentifierDetector, IdentifierType,
    EMAIL_REGEX, PHONE_REGEX, PASSWORD_REGEX,
)

User = get_user_model()


# =====================================================================
# REGISTER
# =====================================================================
class RegisterSerializer(serializers.Serializer):
    """
    Ro'yxatdan o'tish: bitta maydon (email_telefon_raqami) orqali email YOKI telefon kiritiladi.
    Tizim avtomatik aniqlaydi — email yoki telefon.
    """
    email_telefon_raqami = serializers.CharField(
        required=True,
        help_text="Email manzili yoki telefon raqami (+998 xx xxx xx xx)"
    )
    full_name = serializers.CharField(required=False, allow_blank=True, default="")
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_email_telefon_raqami(self, value):
        """Email yoki telefon formatini aniqlaydi va tekshiradi."""
        try:
            result = IdentifierDetector.detect(value)
        except ValueError as e:
            raise serializers.ValidationError(str(e))

        # Takroriylikni tekshirish
        if result.identifier_type == IdentifierType.EMAIL:
            if User.objects.filter(email=result.normalized).exists():
                raise serializers.ValidationError("Bu email allaqachon ro'yxatdan o'tgan.")
        else:
            if User.objects.filter(phone=result.normalized).exists():
                raise serializers.ValidationError("Bu telefon raqami allaqachon ro'yxatdan o'tgan.")

        # Natijani saqlab qolamiz (validate() va create() da ishlatish uchun)
        self._detection_result = result
        return result.normalized

    def validate_password(self, value):
        if not value:
            raise serializers.ValidationError("Parol kiritish majburiy.")
        if not PASSWORD_REGEX.match(value):
            raise serializers.ValidationError(
                "Parol kamida 8 belgi, bitta raqam va maxsus belgi bo'lishi kerak."
            )
        return value

    def validate_password_confirm(self, value):
        if not value:
            raise serializers.ValidationError("Parolni tasdiqlash majburiy.")
        return value

    def validate(self, attrs):
        if attrs.get("password") != attrs.pop("password_confirm", None):
            raise serializers.ValidationError({"password_confirm": "Parollar mos kelmadi."})
        return attrs

    def create(self, validated_data):
        result = self._detection_result
        identifier_value = validated_data["email_telefon_raqami"]

        if result.identifier_type == IdentifierType.EMAIL:
            user = User(email=identifier_value, phone=None)
        else:
            user = User(email=None, phone=identifier_value)

        user.full_name = validated_data.get("full_name", "")
        user.set_password(validated_data["password"])
        user.save()
        return user


# =====================================================================
# LOGIN
# =====================================================================
class LoginSerializer(serializers.Serializer):
    """Login: email yoki phone (bitta maydon) + parol."""

    login = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(required=False, write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        login = (attrs.get("login") or "").strip()
        password = attrs.get("password")

        if not login:
            raise serializers.ValidationError(
                {"login": "Email yoki telefon raqamini kiriting."}
            )
        if not password:
            raise serializers.ValidationError(
                {"password": "Parolni kiriting."}
            )

        try:
            detected = IdentifierDetector.detect(login)
            is_email = detected.identifier_type == IdentifierType.EMAIL
            normalized_login = detected.normalized
        except ValueError:
            raise serializers.ValidationError(
                {"login": "Email yoki telefon raqami noto'g'ri formatda."}
            )

        if is_email:
            user = User.objects.filter(email=normalized_login).first()
        else:
            user = User.objects.filter(phone=normalized_login).first()

        if not user:
            raise serializers.ValidationError(
                {"login": "Bunday email yoki telefon ro'yxatdan o'tmagan."}
            )
        if not user.check_password(password):
            raise serializers.ValidationError(
                {"password": "Parol noto'g'ri."}
            )

        attrs["user"] = user
        return attrs


# =====================================================================
# LOGOUT
# =====================================================================
class LogoutSerializer(serializers.Serializer):
    """Logout uchun refresh token."""

    refresh = serializers.CharField(required=True, help_text="Blacklist qilinadigan refresh token")


# =====================================================================
# CHANGE PASSWORD
# =====================================================================
class ChangePasswordSerializer(serializers.Serializer):
    """Eski parol va yangi parol orqali parolni o'zgartirish."""

    old_password = serializers.CharField(required=True, write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(required=True, write_only=True, min_length=8, style={"input_type": "password"})
    new_password_confirm = serializers.CharField(required=True, write_only=True, style={"input_type": "password"})

    def validate_old_password(self, value):
        user = self.context.get("user")
        if user and not user.check_password(value):
            raise serializers.ValidationError("Avvalgi parol noto'g'ri.")
        return value

    def validate_new_password(self, value):
        if not value:
            raise serializers.ValidationError("Yangi parol kiritish majburiy.")
        if not PASSWORD_REGEX.match(value):
            raise serializers.ValidationError(
                "Parol kamida 8 belgi, bitta raqam va bitta maxsus belgi bo'lishi kerak."
            )
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Yangi parollar mos kelmadi."})
        if attrs["old_password"] == attrs["new_password"]:
            raise serializers.ValidationError({"new_password": "Yangi parol joriy paroldan farq qilishi kerak."})
        return attrs

    def save(self, **kwargs):
        user = self.context["user"]
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        return user


# =====================================================================
# PROFILE
# =====================================================================
class ProfileSerializer(serializers.ModelSerializer):
    """Profil: ko'rish va o'zgartirish (parol kiritilmaydi)."""
    email = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = User
        fields = ("id", "email", "phone", "full_name")
        read_only_fields = ("id", )
        extra_kwargs = {
            "phone": {"required": False, "allow_blank": True},
            "full_name": {"required": False, "allow_blank": True},
        }

    def validate_email(self, value):
        value = (value or "").strip().lower()
        if not value:
            return value
        if not EMAIL_REGEX.match(value) or value.startswith("@"):
            raise serializers.ValidationError("Email noto'g'ri formatda kiritildi. Masalan: misol@gmail.com")
        instance = self.instance
        if instance and User.objects.filter(email=value).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError("Bu email boshqa foydalanuvchi tomonidan ishlatilmoqda.")
        return value

    def validate_phone(self, value):
        value = (value or "").strip()
        if not value:
            return value
        
        try:
            detected = IdentifierDetector.detect(value)
            if detected.identifier_type != IdentifierType.PHONE:
                raise serializers.ValidationError("Telefon raqami noto'g'ri formatda.")
            value = detected.normalized
        except ValueError as e:
            raise serializers.ValidationError(str(e))
            
        instance = self.instance
        if instance and User.objects.filter(phone=value).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError("Bu telefon raqami boshqa foydalanuvchi tomonidan ishlatilmoqda.")
        return value


# =====================================================================
# FORGOT PASSWORD
# =====================================================================
class ForgotPasswordRequestSerializer(serializers.Serializer):
    """Forgot password: ro'yxatdan o'tgan email so'raladi, unga kod yuboriladi."""

    email = serializers.CharField(required=True)

    def validate_email(self, value):
        value = (value or "").strip().lower()
        if not value:
            raise serializers.ValidationError("Email kiritish majburiy.")
        if not EMAIL_REGEX.match(value) or value.startswith("@"):
            raise serializers.ValidationError("Email noto'g'ri formatda kiritildi. Masalan: misol@gmail.com")
        return value


class ForgotPasswordVerifySerializer(serializers.Serializer):
    """Faqat kod tekshiruvi: verify_token + kod to'g'ri bo'lsa reset_token qaytariladi."""

    verify_token = serializers.CharField(required=True)
    code = serializers.CharField(required=True)


class ForgotPasswordVerifyResponseSerializer(serializers.Serializer):
    """Verify endpoint javobi."""
    reset_token = serializers.CharField()
    message = serializers.CharField()


class ForgotPasswordResetSerializer(serializers.Serializer):
    """reset_token + yangi parol: parol yangilanadi."""

    reset_token = serializers.CharField(required=True, trim_whitespace=True)
    new_password = serializers.CharField(required=True, write_only=True, min_length=8, style={"input_type": "password"})
    new_password_confirm = serializers.CharField(required=True, write_only=True, style={"input_type": "password"})

    def validate_new_password(self, value):
        if not value:
            raise serializers.ValidationError("Yangi parol kiritish majburiy.")
        if not PASSWORD_REGEX.match(value):
            raise serializers.ValidationError(
                "Parol kamida 8 belgi, bitta raqam va bitta maxsus belgi bo'lishi kerak."
            )
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Yangi parollar mos kelmadi."})
        return attrs
