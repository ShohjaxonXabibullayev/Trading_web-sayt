"""
To'lov serializerlari — Order yaratish va ko'rsatish.

Xavfsizlik:
- amount server tomonida hisoblanadi (frontenddan kelmaydi)  
- challenge faol va sotuvda bo'lishi tekshiriladi
- foydalanuvchining takroriy buyurtmasi oldini oladi
"""
from rest_framework import serializers
from django.utils import timezone

from .models import Order
from .services import generate_payme_checkout_url
from trading.models import Challenge
from trading.serializers import ChallengeSerializer


class OrderCreateSerializer(serializers.Serializer):
    """
    Buyurtma yaratish uchun kiruvchi ma'lumot.
    Foydalanuvchi faqat challenge_id yuboradi — qolganini server hisoblaydi.
    """
    challenge_id = serializers.PrimaryKeyRelatedField(
        queryset=Challenge.objects.filter(is_active=True),
        write_only=True,
        help_text="Sotib olinayotgan challenge (tarif) ning ID si"
    )

    def validate_challenge_id(self, challenge):
        """Challenge ning faolligini va sotuvda ekanligini tekshirish."""
        if not challenge.is_active:
            raise serializers.ValidationError(
                "Bu tarif hozirda sotuvda mavjud emas."
            )
        return challenge

    def validate(self, attrs):
        """Takroriy pending buyurtma yo'qligini tekshirish."""
        user = self.context['request'].user
        challenge = attrs['challenge_id']

        # Foydalanuvchining shu challenge uchun allaqachon faol buyurtmasi bormi?
        existing_pending = Order.objects.filter(
            user=user,
            challenge=challenge,
            status__in=[Order.Status.PENDING, Order.Status.PAYING],
            expires_at__gt=timezone.now()
        ).first()

        if existing_pending:
            raise serializers.ValidationError({
                "challenge_id": (
                    "Sizda bu tarif uchun allaqachon faol buyurtma mavjud. "
                    f"Buyurtma ID: {existing_pending.id}"
                )
            })

        return attrs

    def create(self, validated_data):
        """Buyurtma yaratish va Payme checkout URL generatsiya qilish."""
        user = self.context['request'].user
        challenge = validated_data['challenge_id']

        # Summani so'mda hisoblash (Challenge price USD da,
        # lekin Payme so'mda ishlaydi. Hozircha 1:1 ratio ishlatamiz.
        # Real loyihada valyuta kursi qo'shiladi.)
        amount_som = challenge.price  # Bu yerda conversion logic bo'lishi mumkin

        order = Order.objects.create(
            user=user,
            challenge=challenge,
            amount=amount_som,
            provider=Order.Provider.PAYME,
            status=Order.Status.PENDING,
        )

        # Payme checkout URL ni order ga biriktirish (response uchun)
        order._checkout_url = generate_payme_checkout_url(order)

        return order

    def to_representation(self, instance):
        """Yaratilgan buyurtma ma'lumotlarini qaytarish."""
        return OrderSerializer(instance, context=self.context).data


class OrderSerializer(serializers.ModelSerializer):
    """Buyurtma batafsil ma'lumotlari (foydalanuvchi uchun)."""
    challenge_detail = ChallengeSerializer(source='challenge', read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True
    )
    checkout_url = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'id',
            'challenge',
            'challenge_detail',
            'amount',
            'provider',
            'status',
            'status_display',
            'checkout_url',
            'expires_at',
            'paid_at',
            'created_at',
        ]
        read_only_fields = fields

    def get_checkout_url(self, obj):
        """
        Checkout URL faqat pending/paying holatdagi buyurtmalar uchun qaytariladi.
        To'langan yoki bekor qilingan buyurtmalar uchun None.
        """
        # Agar to'g'ridan-to'g'ri create dan kelgan bo'lsa
        if hasattr(obj, '_checkout_url'):
            return obj._checkout_url

        # Faqat to'lanmagan buyurtmalar uchun URL qaytarish
        if obj.can_be_paid:
            return generate_payme_checkout_url(obj)
        return None


class OrderListSerializer(serializers.ModelSerializer):
    """Buyurtmalar ro'yxati uchun (yengil format)."""
    challenge_name = serializers.CharField(
        source='challenge.name', read_only=True, default=None
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True
    )

    class Meta:
        model = Order
        fields = [
            'id',
            'challenge_name',
            'amount',
            'status',
            'status_display',
            'paid_at',
            'created_at',
        ]
        read_only_fields = fields


class PaymeSubscribeInitSerializer(serializers.Serializer):
    """Karta ma'lumotlarini qabul qilib to'lovni boshlash."""
    challenge_id = serializers.PrimaryKeyRelatedField(
        queryset=Challenge.objects.filter(is_active=True),
        help_text="Sotib olinayotgan challenge ID si"
    )
    card_number = serializers.CharField(
        max_length=20,
        help_text="Karta raqami (bo'shliqlar bilan yoki bo'shliqlarsiz)"
    )
    expire_date = serializers.CharField(
        max_length=5,
        help_text="Amal qilish muddati (MM/YY yoki MMYY formatda)"
    )

    def validate_card_number(self, value):
        cleaned = value.replace(" ", "")
        if not cleaned.isdigit() or len(cleaned) != 16:
            raise serializers.ValidationError("Karta raqami 16 ta raqamdan iborat bo'lishi kerak.")
        return cleaned

    def validate_expire_date(self, value):
        cleaned = value.replace("/", "")
        if not cleaned.isdigit() or len(cleaned) != 4:
            raise serializers.ValidationError("Amal qilish muddati noto'g'ri (MMYY kutilmoqda).")
        month = int(cleaned[:2])
        if month < 1 or month > 12:
            raise serializers.ValidationError("Oy noto'g'ri ko'rsatilgan.")
        return cleaned

    def validate(self, attrs):
        user = self.context['request'].user
        challenge = attrs['challenge_id']

        # Foydalanuvchining shu challenge uchun allaqachon faol buyurtmasi bormi?
        existing_pending = Order.objects.filter(
            user=user,
            challenge=challenge,
            status__in=[Order.Status.PENDING, Order.Status.PAYING],
            expires_at__gt=timezone.now()
        ).first()

        if existing_pending:
            raise serializers.ValidationError({
                "challenge_id": (
                    "Sizda bu tarif uchun allaqachon faol buyurtma mavjud. "
                    f"Buyurtma ID: {existing_pending.id}"
                )
            })

        return attrs


class PaymeSubscribeVerifySerializer(serializers.Serializer):
    """SMS kodni qabul qilib to'lovni yakunlash."""
    order_id = serializers.UUIDField(help_text="Yaratilgan buyurtma ID si")
    token = serializers.CharField(help_text="Karta tokeni (Init dan qaytgan)")
    receipt_id = serializers.CharField(help_text="Kvitansiya ID si (Init dan qaytgan)")
    code = serializers.CharField(
        max_length=6,
        help_text="Telefon raqamiga kelgan 6 xonali SMS kod"
    )

    def validate_order_id(self, value):
        user = self.context['request'].user
        try:
            order = Order.objects.get(id=value, user=user)
        except Order.DoesNotExist:
            raise serializers.ValidationError("Buyurtma topilmadi yoki bu sizga tegishli emas.")
        
        if not order.can_be_paid:
            raise serializers.ValidationError(f"Bu buyurtmani to'lab bo'lmaydi. Holat: {order.get_status_display()}")
            
        return order
