from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Competition(models.Model):
    """
    Musobaqa — platformaning asosiy ob'ekti.
    Admin panel orqali yaratiladi va boshqariladi.
    """
    STATUS_CHOICES = (
        ('upcoming', 'Kutilmoqda'),
        ('active', 'Faol (Davom etmoqda)'),
        ('finished', 'Tugagan'),
    )

    title = models.CharField(max_length=255, verbose_name="Musobaqa nomi")
    description = models.TextField(blank=True, null=True, verbose_name="Tavsif")
    rules = models.TextField(blank=True, null=True, verbose_name="Musobaqa qoidalari")

    start_date = models.DateTimeField(verbose_name="Boshlanish sanasi va vaqti")
    end_date = models.DateTimeField(verbose_name="Tugash sanasi va vaqti")

    challenges = models.ManyToManyField(
        'trading.Challenge', 
        related_name='competitions', 
        verbose_name="Ruxsat etilgan tariflar (Challenges)"
    )

    prize_pool = models.DecimalField(
        max_digits=15, decimal_places=2, default=0,
        verbose_name="Sovrin fondi (USD)"
    )

    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='upcoming',
        verbose_name="Holat"
    )
    is_active = models.BooleanField(default=True, verbose_name="Ko'rinib tursinmi?")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Musobaqa"
        verbose_name_plural = "Musobaqalar"
        ordering = ["-start_date"]
        db_table = "competitions_competition"

    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"

    @property
    def current_participants_count(self):
        return self.registrations.filter(status='active').count()


class CompetitionRegistration(models.Model):
    """
    Foydalanuvchining musobaqaga ro'yxatdan o'tishi.
    To'lov muvaffaqiyatli bo'lgandan so'ng yaratiladi.
    """
    STATUS_CHOICES = (
        ('pending', 'Kutilmoqda'),
        ('active', 'Faol (Musobaqada)'),
        ('disqualified', 'Diskvalifikatsiya qilindi'),
        ('finished', 'Tugagan'),
    )

    user = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='competition_registrations',
        verbose_name="Ishtirokchi"
    )
    competition = models.ForeignKey(
        Competition, on_delete=models.CASCADE,
        related_name='registrations',
        verbose_name="Musobaqa"
    )
    challenge = models.ForeignKey(
        'trading.Challenge', 
        on_delete=models.CASCADE, 
        related_name='registrations', 
        verbose_name="Tanlangan tarif",
        null=True, blank=True
    )
    # To'lov va trading account ga bog'lash (ixtiyoriy, pastroq ulanadi)
    payment_ref = models.CharField(
        max_length=255, blank=True, null=True,
        verbose_name="To'lov ID (Payment UUID)"
    )

    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending',
        verbose_name="Holat"
    )

    registered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Musobaqa ishtirokchisi"
        verbose_name_plural = "Musobaqa ishtirokchilari"
        ordering = ["-registered_at"]
        # Bir foydalanuvchi bir musobaqaga bir marta ro'yxatdan o'ta oladi
        unique_together = [("user", "competition")]
        db_table = "competitions_registration"

    def __str__(self):
        user_id = self.user.email or self.user.phone
        return f"{user_id} — {self.competition.title}"
