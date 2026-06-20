from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Challenge(models.Model):
    """
    Sotib olinishi mumkin bo'lgan musobaqa paketlari.
    Masalan: $5,000 lik challenge, $10,000 lik challenge.
    """
    name = models.CharField(max_length=255, verbose_name="Challenge nomi")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Sotib olish narxi (USD)")
    balance = models.DecimalField(max_digits=15, decimal_places=2, verbose_name="Beriladigan balans (USD)")
    rules = models.TextField(blank=True, null=True, verbose_name="Qoidalar va cheklovlar")
    
    is_active = models.BooleanField(default=True, verbose_name="Sotuv uchun faolmi?")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Challenge"
        verbose_name_plural = "Challengelar"
        ordering = ["price"]

    def __str__(self):
        return f"{self.name} - ${self.price}"


class TradingAccount(models.Model):
    """
    To'lov amalga oshirilgandan so'ng, foydalanuvchiga taqdim etiladigan 
    Mybox (yoki boshqa platformadagi) savdo akkaunti ma'lumotlari.
    """
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('breached', 'Breached (Qoida buzilgan)'),
        ('completed', 'Completed (Muvaffaqiyatli o\'tgan)'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='trading_accounts')
    challenge = models.ForeignKey(Challenge, on_delete=models.RESTRICT, related_name='accounts')
    
    # Mybox tizimidagi hisob ma'lumotlari
    mybox_login = models.CharField(max_length=100, unique=True, verbose_name="Mybox Login ID")
    mybox_password = models.CharField(max_length=255, verbose_name="Mybox Parol")
    mybox_server = models.CharField(max_length=255, default="Mybox-Demo-Server", verbose_name="Mybox Servery")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name="Akkaunt holati")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Trading Akkaunt"
        verbose_name_plural = "Trading Akkauntlar"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email or self.user.phone} - {self.challenge.name} ({self.mybox_login})"
