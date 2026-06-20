"""
To'lov (Order) modeli — platformaning moliyaviy yuragi.
Har bir to'lov tranzaksiyasi shu yerda saqlanadi va boshqariladi.

Xavfsizlik tamoyillari:
- UUID asosidagi primary key (tashqaridan predict qilib bo'lmaydi)
- Payme tranzaksiya ID unikal indekslanadi (replay attack oldini oladi)
- Webhook raw data audit uchun JSON sifatida saqlanadi
- Order 15 daqiqadan keyin avtomatik expire bo'ladi
- Amount server tomonida belgilanadi (frontendga ishonilmaydi)
"""
import uuid
from decimal import Decimal

from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

# Payme summani tiyinda saqlaydi (1 so'm = 100 tiyin)
PAYME_TIYIN_MULTIPLIER = 100


class Order(models.Model):
    """
    Foydalanuvchining challenge sotib olish buyurtmasi.
    Payment provider (Payme) orqali to'lanadi.
    """

    class Status(models.TextChoices):
        PENDING = 'pending', 'Kutilmoqda'
        PAYING = 'paying', "To'lanmoqda"  # Payme CreateTransaction
        PAID = 'paid', 'Muvaffaqiyatli'
        FAILED = 'failed', 'Xato / Bekor qilingan'
        CANCELLED = 'cancelled', 'Bekor qilingan'
        EXPIRED = 'expired', 'Muddati o\'tgan'

    class Provider(models.TextChoices):
        PAYME = 'payme', 'Payme'
        # Kelajakda boshqa provayderlar qo'shilishi mumkin:
        # CLICK = 'click', 'Click'

    # === Asosiy maydonlar ===
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='orders',
        verbose_name="Foydalanuvchi"
    )
    challenge = models.ForeignKey(
        'trading.Challenge',
        on_delete=models.SET_NULL,
        null=True,
        related_name='orders',
        verbose_name="Challenge (tarif)"
    )

    # === Moliyaviy maydonlar ===
    amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        verbose_name="Summa (so'm)"
    )
    provider = models.CharField(
        max_length=20,
        choices=Provider.choices,
        default=Provider.PAYME,
        verbose_name="To'lov provayderi"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Holat",
        db_index=True
    )

    # === Payme integratsiya maydonlari ===
    payme_transaction_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        unique=True,
        verbose_name="Payme tranzaksiya ID",
        help_text="Payme tomonidan yaratilgan unikal tranzaksiya identifikatori"
    )
    payme_create_time = models.BigIntegerField(
        null=True, blank=True,
        verbose_name="Payme tranzaksiya yaratilgan vaqt (ms)"
    )
    payme_perform_time = models.BigIntegerField(
        null=True, blank=True,
        verbose_name="Payme tranzaksiya bajarilgan vaqt (ms)"
    )
    payme_cancel_time = models.BigIntegerField(
        null=True, blank=True,
        verbose_name="Payme tranzaksiya bekor qilingan vaqt (ms)"
    )
    payme_reason = models.SmallIntegerField(
        null=True, blank=True,
        verbose_name="Payme bekor qilish sababi"
    )
    payme_state = models.SmallIntegerField(
        default=0,
        verbose_name="Payme holat kodi",
        help_text="Payme protokolidagi state: 0=yaratilmagan, 1=yaratilgan, 2=bajarilgan, -1=bekor(yaratilgandan), -2=bekor(bajarilgandan)"
    )

    # === Audit va xavfsizlik ===
    raw_webhook_data = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Webhook xom ma'lumoti",
        help_text="Audit uchun Payme dan kelgan barcha ma'lumotlar saqlanadi"
    )
    ip_address = models.GenericIPAddressField(
        null=True, blank=True,
        verbose_name="IP manzil"
    )

    # === Vaqt belgilari ===
    expires_at = models.DateTimeField(
        verbose_name="Buyurtma amal qilish muddati",
        help_text="Shu vaqtgacha to'lanmasa, buyurtma avtomatik bekor bo'ladi"
    )
    paid_at = models.DateTimeField(
        null=True, blank=True,
        verbose_name="To'langan vaqt"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Buyurtma"
        verbose_name_plural = "Buyurtmalar"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=['status', 'provider']),
            models.Index(fields=['user', 'status']),
            models.Index(fields=['expires_at']),
        ]

    def __str__(self):
        user_display = self.user.email or self.user.phone or str(self.user.id)
        return f"#{str(self.id)[:8]} — {user_display} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        # Yangi order uchun expires_at avtomat belgilash
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(minutes=15)
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        """Buyurtma muddati o'tganmi?"""
        return (
            self.status == self.Status.PENDING
            and timezone.now() > self.expires_at
        )

    @property
    def amount_in_tiyin(self) -> int:
        """Payme tiyinda summa so'raydi. So'mni tiyinga aylantiradi."""
        return int(self.amount * PAYME_TIYIN_MULTIPLIER)

    @property
    def can_be_paid(self) -> bool:
        """Buyurtmani to'lash mumkinmi?"""
        return self.status in (self.Status.PENDING, self.Status.PAYING) and not self.is_expired

    def mark_as_expired(self):
        """Muddati o'tgan buyurtmani belgilash."""
        if self.is_expired:
            self.status = self.Status.EXPIRED
            self.save(update_fields=['status', 'updated_at'])
