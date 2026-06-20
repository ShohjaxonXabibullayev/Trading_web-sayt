"""
To'lov views — Payme webhook handler va Order management.

Xavfsizlik:
- PaymeWebhookView: CSRF o'chirilgan (Payme tashqaridan so'rov yuboradi),
  lekin Basic Auth orqali himoyalangan.
- OrderCreateView: Faqat authenticated foydalanuvchilar uchun.
- OrderDetailView: Faqat o'z buyurtmasini ko'radi (ownership check).
"""
import json
import logging
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import Order
from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    OrderListSerializer,
    PaymeSubscribeInitSerializer,
    PaymeSubscribeVerifySerializer,
)
from .services import (
    verify_payme_auth,
    check_perform_transaction,
    create_transaction,
    perform_transaction,
    cancel_transaction,
    check_transaction,
    PaymeError,
    _error_response,
    PaymeSubscribeAPI,
)

logger = logging.getLogger('payments.payme')


# =====================================================
# 1. ORDER YARATISH (Foydalanuvchi uchun)
# =====================================================

@extend_schema(
    tags=["Payments"],
    summary="Buyurtma yaratish",
    description=(
        "Foydalanuvchi challenge tanlaydi → tizim buyurtma yaratadi → "
        "Payme checkout URL qaytariladi. Foydalanuvchi shu URL ga redirect qilinadi.\n\n"
        "**Buyurtma 15 daqiqa ichida to'lanmasa, avtomatik bekor bo'ladi.**"
    ),
    request=OrderCreateSerializer,
    responses={201: OrderSerializer}
)
class OrderCreateView(generics.CreateAPIView):
    """Yangi to'lov buyurtmasini yaratish."""
    serializer_class = OrderCreateSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


# =====================================================
# 2. BUYURTMA HOLATI (Foydalanuvchi uchun)
# =====================================================

@extend_schema(
    tags=["Payments"],
    summary="Buyurtma holatini tekshirish",
    description="Foydalanuvchi o'z buyurtmasining holatini ko'radi: pending, paying, paid, failed, expired.",
)
class OrderDetailView(generics.RetrieveAPIView):
    """Bitta buyurtmaning batafsil holatini ko'rish (faqat o'ziniki)."""
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)


# =====================================================
# 3. MENING BUYURTMALARIM TARIXI
# =====================================================

@extend_schema(
    tags=["Payments"],
    summary="Mening buyurtmalarim",
    description="Foydalanuvchining barcha buyurtmalari tarixi.",
)
class MyOrdersView(generics.ListAPIView):
    """Foydalanuvchining barcha buyurtmalari ro'yxati."""
    serializer_class = OrderListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(
            user=self.request.user
        ).select_related('challenge').order_by('-created_at')


# =====================================================
# 4. PAYME WEBHOOK (Eng muhim — xavfsizlik markazi)
# =====================================================

@method_decorator(csrf_exempt, name='dispatch')
class PaymeWebhookView(APIView):
    """
    Payme Merchant API webhook handler.
    
    Payme bu endpointga JSON-RPC 2.0 formatida so'rov yuboradi.
    Barcha so'rovlar Basic Auth bilan himoyalangan.
    
    ⚠️  Bu endpoint HECH QACHON frontenddan chaqirilmasligi kerak!
    Faqat Payme serverlari chaqiradi.
    
    Qo'llab-quvvatlanadigan metodlar:
    - CheckPerformTransaction
    - CreateTransaction
    - PerformTransaction
    - CancelTransaction
    - CheckTransaction
    """
    permission_classes = [AllowAny]  # Auth Basic Auth orqali tekshiriladi
    authentication_classes = []  # DRF auth ishlatilmaydi

    # Payme metodlarini service funktsiyalarga mapping
    METHOD_MAP = {
        'CheckPerformTransaction': check_perform_transaction,
        'CreateTransaction': create_transaction,
        'PerformTransaction': perform_transaction,
        'CancelTransaction': cancel_transaction,
        'CheckTransaction': check_transaction,
    }

    def post(self, request):
        """Payme JSON-RPC so'rovini qabul qiladi va ishlov beradi."""

        # 1. XAVFSIZLIK: Basic Auth tekshirish
        if not verify_payme_auth(request):
            logger.warning(
                f"PAYME WEBHOOK: Noto'g'ri auth. IP: {self._get_client_ip(request)}"
            )
            return Response(
                _error_response(
                    PaymeError.INVALID_AUTHORIZATION,
                    "Avtorizatsiya xatosi. Kalit noto'g'ri."
                ),
                status=status.HTTP_200_OK  # Payme doim 200 kutadi
            )

        # 2. JSON bodyni o'qish
        try:
            body = request.data
            if isinstance(body, str):
                body = json.loads(body)
        except (json.JSONDecodeError, Exception) as e:
            logger.error(f"PAYME WEBHOOK: JSON parse xatosi: {e}")
            return Response(
                _error_response(PaymeError.SYSTEM_ERROR, "JSON parse xatosi"),
                status=status.HTTP_200_OK
            )

        method = body.get('method')
        params = body.get('params', {})
        request_id = body.get('id')

        logger.info(
            f"PAYME WEBHOOK: method={method}, "
            f"IP={self._get_client_ip(request)}"
        )

        # 3. Metodni topish
        handler = self.METHOD_MAP.get(method)
        if not handler:
            logger.warning(f"PAYME WEBHOOK: Noma'lum metod: {method}")
            return Response(
                _error_response(
                    PaymeError.METHOD_NOT_FOUND,
                    f"Metod topilmadi: {method}",
                    request_id
                ),
                status=status.HTTP_200_OK
            )

        # 4. Metodni bajarish
        result = handler(params, request_id)

        # 5. Audit: webhook datani buyurtmaga yozish
        self._save_webhook_data(params, body, request)

        return Response(result, status=status.HTTP_200_OK)

    def _get_client_ip(self, request) -> str:
        """Klient IP manzilini aniqlash (proxy orqasida ham)."""
        x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded:
            return x_forwarded.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', 'unknown')

    def _save_webhook_data(self, params: dict, full_body: dict, request):
        """Audit uchun webhook datani buyurtmaga yozish."""
        try:
            # Order IDni params dan olishga harakat
            account = params.get('account', {})
            order_id = account.get('order_id')
            payme_id = params.get('id')

            order = None
            if order_id:
                try:
                    order = Order.objects.get(id=order_id)
                except (Order.DoesNotExist, ValueError):
                    pass

            if not order and payme_id:
                order = Order.objects.filter(
                    payme_transaction_id=payme_id
                ).first()

            if order:
                # Mavjud dataga qo'shish (ustiga yozmaslik uchun)
                existing_data = order.raw_webhook_data or {}
                webhook_log = existing_data.get('webhook_log', [])
                webhook_log.append({
                    'method': full_body.get('method'),
                    'params': params,
                    'ip': self._get_client_ip(request),
                    'timestamp': str(timezone.now()),
                })
                existing_data['webhook_log'] = webhook_log
                order.raw_webhook_data = existing_data
                order.ip_address = self._get_client_ip(request)
                order.save(update_fields=['raw_webhook_data', 'ip_address', 'updated_at'])
        except Exception as e:
            # Audit yozish xato bersa ham, asosiy to'lov jarayonini to'xtatmaslik
            logger.error(f"PAYME WEBHOOK: Audit yozishda xato: {e}")


# =====================================================
# 5. PAYME IN-APP TO'LOV (SUBSCRIBE API)
# =====================================================

@extend_schema(
    tags=["Payments - In-App"],
    summary="Karta orqali to'lovni boshlash (Init)",
    description="Karta ma'lumotlarini qabul qilib, Payme dan SMS kod so'raydi. Qaytarilgan `token` va `receipt_id` ni saqlab qo'ying.",
    request=PaymeSubscribeInitSerializer,
    responses={200: dict}
)
class PaymeSubscribeInitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PaymeSubscribeInitSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        challenge = serializer.validated_data['challenge_id']
        card_number = serializer.validated_data['card_number']
        expire_date = serializer.validated_data['expire_date']
        
        # 1. Order yaratish
        order = Order.objects.create(
            user=request.user,
            challenge=challenge,
            amount=challenge.price, # Hozircha conversion yo'q
            provider=Order.Provider.PAYME,
            status=Order.Status.PENDING,
        )
        
        payme = PaymeSubscribeAPI()
        try:
            # 2. Receipt yaratish
            receipt_id = payme.create_receipt(order)
            
            # 3. Kartani tokenizatsiya qilish
            token = payme.create_card(card_number, expire_date)
            
            # 4. SMS yuborish
            sent, phone = payme.get_verify_code(token)
            
            return Response({
                "order_id": order.id,
                "token": token,
                "receipt_id": receipt_id,
                "phone": phone,
                "message": "SMS kod yuborildi."
            }, status=status.HTTP_200_OK)
            
        except ValueError as e:
            # Payme da xatolik bo'lsa, order ni failed qilish
            order.status = Order.Status.FAILED
            order.save(update_fields=['status', 'updated_at'])
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"PAYME INIT ERROR: {e}")
            return Response({"error": "Tizimda xatolik yuz berdi. Iltimos, keyinroq urinib ko'ring."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema(
    tags=["Payments - In-App"],
    summary="SMS kod bilan to'lovni yakunlash (Verify)",
    description="Kelgan SMS kodni tasdiqlash va pulni yechib olish. Muvaffaqiyatli bo'lsa, Trading Account avtomatik yaratiladi.",
    request=PaymeSubscribeVerifySerializer,
    responses={200: dict}
)
class PaymeSubscribeVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PaymeSubscribeVerifySerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        
        order = serializer.validated_data['order_id']
        token = serializer.validated_data['token']
        receipt_id = serializer.validated_data['receipt_id']
        code = serializer.validated_data['code']
        
        payme = PaymeSubscribeAPI()
        try:
            # 1. SMS kodni tasdiqlash
            verified_token = payme.verify_code(token, code)
            
            # 2. To'lovni amalga oshirish
            receipt_data = payme.pay_receipt(receipt_id, verified_token)
            
            # Payme kvitansiya holatini tekshirish
            # state = 4 (bajarilgan)
            if receipt_data.get("state") == 4:
                # To'lov muvaffaqiyatli
                order.payme_transaction_id = receipt_data.get("_id")
                order.payme_state = 2 # bajarilgan
                order.status = Order.Status.PAID
                order.paid_at = timezone.now()
                order.save(update_fields=['payme_transaction_id', 'payme_state', 'status', 'paid_at', 'updated_at'])
                
                return Response({
                    "status": "success",
                    "message": "To'lov muvaffaqiyatli amalga oshirildi!"
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "status": "pending",
                    "message": "To'lov qabul qilindi, biroq to'liq tasdiqlanmadi."
                }, status=status.HTTP_200_OK)
                
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"PAYME VERIFY ERROR: {e}")
            return Response({"error": "Tasdiqlashda xatolik yuz berdi. Iltimos, keyinroq urinib ko'ring."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
