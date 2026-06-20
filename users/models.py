from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email=None, password=None, **extra_fields):
        """Email yoki telefon bilan user yaratish."""
        if email:
            email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Superuser uchun email majburiy.")
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser is_staff=True bo'lishi kerak.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser is_superuser=True bo'lishi kerak.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """
    Foydalanuvchi: email yoki telefon orqali ro'yxatdan o'tish va login.
    - Email yoki telefondan kamida bittasi bo'lishi shart.
    - Superuser har doim email bilan yaratiladi.
    """
    username = None
    email = models.EmailField("email", unique=True, null=True, blank=True)
    phone = models.CharField("telefon", max_length=20, unique=True, null=True, blank=True)
    full_name = models.CharField("Ism familiya", max_length=255, null=True, blank=True)

    # AbstractUser dan kelgan, lekin biz ishlatmaymiz
    first_name = None
    last_name = None

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "Foydalanuvchi"
        verbose_name_plural = "Foydalanuvchilar"
        db_table = "users_user"

    def save(self, *args, **kwargs):
        # AbstractUser username majburiy, shuning uchun to'ldiramiz
        if not self.username:
            self.username = self.email or self.phone or f"user_{id(self)}"
        super().save(*args, **kwargs)


class PasswordResetRequest(models.Model):
    """Parolni tiklash uchun emailga yuborilgan kod (hash qilingan)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_reset_requests")
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "users_password_reset_request"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "expires_at"])]
