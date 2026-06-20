from django.contrib import admin
from .models import Challenge, TradingAccount


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    """
    Admin panel orqali musobaqa paketlarini yaratish va boshqarish.
    Masalan: $5K Challenge - $49, $10K Challenge - $89
    """
    list_display = ('name', 'price', 'balance', 'is_active')
    list_filter = ('is_active',)
    list_editable = ('is_active',)
    search_fields = ('name',)
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ("Challenge ma'lumotlari", {
            'fields': ('name', 'price', 'balance', 'is_active')
        }),
        ("Qoidalar", {
            'fields': ('rules',)
        }),
        ("Tizim", {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(TradingAccount)
class TradingAccountAdmin(admin.ModelAdmin):
    """
    Foydalanuvchilarga berilgan Mybox / MT5 savdo akkauntlari.
    To'lov muvaffaqiyatli bo'lgandan keyin avtomatik yaratiladi.
    """
    list_display = ('user', 'challenge', 'mybox_login', 'mybox_server', 'status', 'created_at')
    list_filter = ('status', 'mybox_server')
    search_fields = ('user__email', 'user__phone', 'mybox_login')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('status',)
