"""
Buyurtmalar admin paneli.
Admin buyurtmalarni ko'rishi, qidirishi va filtrlashi mumkin.
Lekin status ni qo'lda o'zgartirish taqiqlangan (faqat Payme webhook o'zgartiradi).
"""
from django.contrib import admin
from .models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'short_id', 'user', 'challenge', 'amount',
        'provider', 'status', 'paid_at', 'created_at'
    )
    list_filter = ('status', 'provider', 'created_at')
    search_fields = (
        'id', 'user__email', 'user__phone',
        'payme_transaction_id', 'challenge__name'
    )
    readonly_fields = (
        'id', 'payme_transaction_id', 'payme_create_time',
        'payme_perform_time', 'payme_cancel_time', 'payme_reason',
        'payme_state', 'raw_webhook_data', 'ip_address',
        'paid_at', 'created_at', 'updated_at', 'expires_at'
    )
    list_per_page = 25
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)

    fieldsets = (
        ("Buyurtma ma'lumotlari", {
            'fields': ('id', 'user', 'challenge', 'amount', 'provider', 'status')
        }),
        ("Payme tranzaksiya", {
            'fields': (
                'payme_transaction_id', 'payme_state',
                'payme_create_time', 'payme_perform_time',
                'payme_cancel_time', 'payme_reason'
            ),
            'classes': ('collapse',),
            'description': "Payme tomonidan boshqariladigan maydonlar. Qo'lda o'zgartirish mumkin emas."
        }),
        ("Xavfsizlik va audit", {
            'fields': ('ip_address', 'raw_webhook_data'),
            'classes': ('collapse',),
        }),
        ("Vaqt belgilari", {
            'fields': ('expires_at', 'paid_at', 'created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def short_id(self, obj):
        """UUID ning qisqa ko'rinishi."""
        return str(obj.id)[:8] + "..."
    short_id.short_description = "ID"

    def has_add_permission(self, request):
        """Admin paneldan buyurtma yaratish taqiqlangan. Faqat API orqali."""
        return False

    def has_change_permission(self, request, obj=None):
        """Admin faqat ko'rishi mumkin, o'zgartira olmaydi (xavfsizlik)."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Buyurtmalarni o'chirish taqiqlangan (audit trail saqlanishi kerak)."""
        return False
