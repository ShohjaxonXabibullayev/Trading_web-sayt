"""
Payme Merchant API xizmat qatlami (Service Layer).

Payme JSON-RPC 2.0 protokolidan foydalanadi.
Bu modul Paymening 5 ta asosiy metodini to'liq boshqaradi:

1. CheckPerformTransaction — Buyurtmani to'lash mumkinmi?
2. CreateTransaction    — Tranzaksiya yaratish (pul band qilish)
3. PerformTransaction   — To'lovni amalga oshirish (tasdiqlash)
4. CancelTransaction    — To'lovni bekor qilish
5. CheckTransaction     — Tranzaksiya holatini tekshirish

Xavfsizlik:
- Basic Auth signature tekshirish
- Amount verification (summa mos kelishini tekshirish)
- Idempotency (bir xil tranzaksiya ikki marta qayta ishlanmaydi)
- Replay Attack Prevention (unikal payme_transaction_id)
- Expired order protection
"""
import base64
import time
import logging
import requests

from django.conf import settings
from django.utils import timezone

from payments.models import Order

logger = logging.getLogger('payments.payme')


# === Payme xato kodlari (rasmiy hujjatdan) ===
class PaymeError:
    """Payme ning standart xato kodlari."""
    INVALID_AMOUNT = -31001
    ORDER_NOT_FOUND = -31050
    CANT_PERFORM = -31008
    TRANSACTION_NOT_FOUND = -31003
    INVALID_ACCOUNT = -31050
    METHOD_NOT_FOUND = -32601
    INVALID_AUTHORIZATION = -32504
    SYSTEM_ERROR = -32400


def _error_response(code: int, message: str, request_id=None) -> dict:
    """Payme JSON-RPC xato javobini yaratuvchi yordamchi funksiya (DRY)."""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {
            "code": code,
            "message": {"uz": message, "ru": message, "en": message}
        }
    }


def _success_response(result: dict, request_id=None) -> dict:
    """Payme JSON-RPC muvaffaqiyatli javobini yaratuvchi yordamchi funksiya (DRY)."""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": result
    }


def _current_time_ms() -> int:
    """Hozirgi vaqtni millisekundlarda qaytaradi (Payme formati)."""
    return int(time.time() * 1000)


# =====================================================
# XAVFSIZLIK: Payme Basic Auth tekshirish
# =====================================================

def verify_payme_auth(request) -> bool:
    """
    Payme webhook so'rovining haqiqiyligini tekshiradi.
    Authorization headerdagi Basic Auth ni merchant key bilan solishtiradi.
    
    Payme quyidagicha header yuboradi:
    Authorization: Basic base64(Paycom:KEY)
    """
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    if not auth_header.startswith('Basic '):
        logger.warning("PAYME AUTH: Authorization header topilmadi yoki Basic emas")
        return False

    try:
        # "Basic dXNlcjpwYXNz" → "dXNlcjpwYXNz" → decode → "user:pass"
        encoded = auth_header.split(' ', 1)[1]
        decoded = base64.b64decode(encoded).decode('utf-8')
        username, password = decoded.split(':', 1)
    except (IndexError, ValueError, UnicodeDecodeError):
        logger.warning("PAYME AUTH: Authorization header noto'g'ri formatda")
        return False

    # Payme kalitini tekshirish (test yoki prod - .env ga qarab)
    expected_key = settings.PAYME_KEY
    if username != 'Paycom' or password != expected_key:
        logger.warning(
            f"PAYME AUTH: Kalit mos kelmadi. Kelgan username: {username}"
        )
        return False

    return True


# =====================================================
# PAYME MERCHANT API METODLARI
# =====================================================

def check_perform_transaction(params: dict, request_id=None) -> dict:
    """
    CheckPerformTransaction — Buyurtmani to'lash mumkinligini tekshiradi.
    
    Payme to'lovdan OLDIN chaqiradi:
    1. Buyurtma bormi?
    2. Summa to'g'rimi?
    3. Muddati o'tmaganmi?
    """
    logger.info(f"PAYME: CheckPerformTransaction params={params}")

    # 1. Account ma'lumotlarini olish
    account = params.get('account', {})
    order_id = account.get('order_id')
    amount = params.get('amount')

    if not order_id or amount is None:
        return _error_response(
            PaymeError.INVALID_ACCOUNT,
            "order_id yoki amount ko'rsatilmagan",
            request_id
        )

    # 2. Buyurtmani topish
    try:
        order = Order.objects.get(id=order_id)
    except (Order.DoesNotExist, ValueError):
        return _error_response(
            PaymeError.ORDER_NOT_FOUND,
            f"Buyurtma topilmadi: {order_id}",
            request_id
        )

    # 3. Muddati o'tganmi?
    if order.is_expired:
        order.mark_as_expired()
        return _error_response(
            PaymeError.CANT_PERFORM,
            "Buyurtma muddati o'tgan",
            request_id
        )

    # 4. Holat tekshirish
    if not order.can_be_paid:
        return _error_response(
            PaymeError.CANT_PERFORM,
            f"Buyurtma to'lab bo'lmaydi. Holat: {order.status}",
            request_id
        )

    # 5. MUHIM: Summani tekshirish (Anti-fraud)
    if amount != order.amount_in_tiyin:
        return _error_response(
            PaymeError.INVALID_AMOUNT,
            f"Summa mos kelmadi. Kutilgan: {order.amount_in_tiyin}, Kelgan: {amount}",
            request_id
        )

    return _success_response({"allow": True}, request_id)


def create_transaction(params: dict, request_id=None) -> dict:
    """
    CreateTransaction — Payme tranzaksiya yaratadi (pul band qilinadi).
    
    Idempotency: Agar shu payme_transaction_id bilan tranzaksiya allaqachon 
    yaratilgan bo'lsa, xato bermaydi — mavjudini qaytaradi.
    """
    logger.info(f"PAYME: CreateTransaction params={params}")

    payme_id = params.get('id')
    payme_time = params.get('time')
    account = params.get('account', {})
    order_id = account.get('order_id')
    amount = params.get('amount')

    # 1. Buyurtmani topish
    try:
        order = Order.objects.get(id=order_id)
    except (Order.DoesNotExist, ValueError):
        return _error_response(
            PaymeError.ORDER_NOT_FOUND,
            f"Buyurtma topilmadi: {order_id}",
            request_id
        )

    # 2. Summa tekshirish
    if amount != order.amount_in_tiyin:
        return _error_response(
            PaymeError.INVALID_AMOUNT,
            "Summa mos kelmadi",
            request_id
        )

    # 3. Idempotency: Bu payme_id bilan allaqachon tranzaksiya bormi?
    existing = Order.objects.filter(payme_transaction_id=payme_id).first()
    if existing:
        if existing.id != order.id:
            # Boshqa buyurtmaga tegishli payme_id — bu xato
            return _error_response(
                PaymeError.CANT_PERFORM,
                "Bu tranzaksiya ID boshqa buyurtmaga tegishli",
                request_id
            )
        # Xuddi shu buyurtma — idempotent javob qaytarish
        return _success_response({
            "create_time": existing.payme_create_time,
            "transaction": str(existing.id),
            "state": existing.payme_state,
        }, request_id)

    # 4. Buyurtma to'lash mumkinmi?
    if order.is_expired:
        order.mark_as_expired()
        return _error_response(
            PaymeError.CANT_PERFORM,
            "Buyurtma muddati o'tgan",
            request_id
        )

    if not order.can_be_paid:
        return _error_response(
            PaymeError.CANT_PERFORM,
            f"Buyurtma to'lab bo'lmaydi. Holat: {order.status}",
            request_id
        )

    # 5. Tranzaksiyani ro'yxatdan o'tkazish
    order.payme_transaction_id = payme_id
    order.payme_create_time = payme_time
    order.payme_state = 1  # Payme: 1 = tranzaksiya yaratilgan
    order.status = Order.Status.PAYING
    order.save(update_fields=[
        'payme_transaction_id', 'payme_create_time',
        'payme_state', 'status', 'updated_at'
    ])

    logger.info(f"PAYME: CreateTransaction MUVAFFAQIYATLI. Order: {order.id}")

    return _success_response({
        "create_time": order.payme_create_time,
        "transaction": str(order.id),
        "state": order.payme_state,
    }, request_id)


def perform_transaction(params: dict, request_id=None) -> dict:
    """
    PerformTransaction — To'lovni tasdiqlaydi (pul yechib olinadi).
    
    Bu metod faqat Payme tomonidan chaqiriladi, HECH QACHON frontend dan emas.
    Foydalanuvchi kartasidan pul yechilganini tasdiqlaydi.
    """
    logger.info(f"PAYME: PerformTransaction params={params}")

    payme_id = params.get('id')

    # 1. Tranzaksiyani topish
    try:
        order = Order.objects.get(payme_transaction_id=payme_id)
    except Order.DoesNotExist:
        return _error_response(
            PaymeError.TRANSACTION_NOT_FOUND,
            f"Tranzaksiya topilmadi: {payme_id}",
            request_id
        )

    # 2. Idempotency: allaqachon bajarilganmi?
    if order.payme_state == 2:
        return _success_response({
            "transaction": str(order.id),
            "perform_time": order.payme_perform_time,
            "state": order.payme_state,
        }, request_id)

    # 3. Tranzaksiya yaratilgan holatda bo'lishi kerak (state=1)
    if order.payme_state != 1:
        return _error_response(
            PaymeError.CANT_PERFORM,
            f"Tranzaksiyani bajarib bo'lmaydi. State: {order.payme_state}",
            request_id
        )

    # 4. TO'LOVNI TASDIQLASH — eng muhim qism
    now_ms = _current_time_ms()
    order.payme_state = 2  # Payme: 2 = tranzaksiya bajarilgan
    order.payme_perform_time = now_ms
    order.status = Order.Status.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=[
        'payme_state', 'payme_perform_time',
        'status', 'paid_at', 'updated_at'
    ])

    logger.info(f"PAYME: PerformTransaction MUVAFFAQIYATLI. Order: {order.id}, To'langan summa: {order.amount}")

    return _success_response({
        "transaction": str(order.id),
        "perform_time": order.payme_perform_time,
        "state": order.payme_state,
    }, request_id)


def cancel_transaction(params: dict, request_id=None) -> dict:
    """
    CancelTransaction — To'lovni bekor qiladi (refund).
    
    Payme 2 holatda bekor qilishi mumkin:
    - state=1 → Yaratilgan, lekin bajarilmagan. state → -1
    - state=2 → Bajarilgan. state → -2 (refund)
    """
    logger.info(f"PAYME: CancelTransaction params={params}")

    payme_id = params.get('id')
    reason = params.get('reason')

    try:
        order = Order.objects.get(payme_transaction_id=payme_id)
    except Order.DoesNotExist:
        return _error_response(
            PaymeError.TRANSACTION_NOT_FOUND,
            f"Tranzaksiya topilmadi: {payme_id}",
            request_id
        )

    # Idempotency: allaqachon bekor qilinganmi?
    if order.payme_state in (-1, -2):
        return _success_response({
            "transaction": str(order.id),
            "cancel_time": order.payme_cancel_time,
            "state": order.payme_state,
        }, request_id)

    now_ms = _current_time_ms()

    if order.payme_state == 1:
        # Yaratilgan lekin bajarilmagan — oddiy bekor qilish
        order.payme_state = -1
        order.status = Order.Status.CANCELLED
    elif order.payme_state == 2:
        # Bajarilgan — refund
        order.payme_state = -2
        order.status = Order.Status.CANCELLED
    else:
        return _error_response(
            PaymeError.CANT_PERFORM,
            f"Tranzaksiyani bekor qilib bo'lmaydi. State: {order.payme_state}",
            request_id
        )

    order.payme_cancel_time = now_ms
    order.payme_reason = reason
    order.save(update_fields=[
        'payme_state', 'payme_cancel_time',
        'payme_reason', 'status', 'updated_at'
    ])

    logger.info(f"PAYME: CancelTransaction. Order: {order.id}, Sabab: {reason}")

    return _success_response({
        "transaction": str(order.id),
        "cancel_time": order.payme_cancel_time,
        "state": order.payme_state,
    }, request_id)


def check_transaction(params: dict, request_id=None) -> dict:
    """
    CheckTransaction — Tranzaksiya holatini tekshiradi.
    Payme istalgan vaqtda chaqirishi mumkin.
    """
    logger.info(f"PAYME: CheckTransaction params={params}")

    payme_id = params.get('id')

    try:
        order = Order.objects.get(payme_transaction_id=payme_id)
    except Order.DoesNotExist:
        return _error_response(
            PaymeError.TRANSACTION_NOT_FOUND,
            f"Tranzaksiya topilmadi: {payme_id}",
            request_id
        )

    return _success_response({
        "create_time": order.payme_create_time,
        "perform_time": order.payme_perform_time or 0,
        "cancel_time": order.payme_cancel_time or 0,
        "transaction": str(order.id),
        "state": order.payme_state,
        "reason": order.payme_reason,
    }, request_id)


# =====================================================
# PAYME CHECKOUT URL GENERATSIYA
# =====================================================

def generate_payme_checkout_url(order: Order) -> str:
    """
    Foydalanuvchi to'lov sahifasiga redirect qilinadigan URL yaratadi.
    
    Format: https://checkout.paycom.uz/{base64_encoded_params}
    Test rejimida: https://checkout.test.paycom.uz
    
    Payme hujjati bo'yicha parametrlar:
    m = merchant_id
    ac.order_id = buyurtma ID
    a = summa (tiyinda)
    """
    merchant_id = settings.PAYME_MERCHANT_ID
    is_test = settings.PAYME_IS_TEST_MODE

    params_str = (
        f"m={merchant_id};"
        f"ac.order_id={order.id};"
        f"a={order.amount_in_tiyin}"
    )
    encoded = base64.b64encode(params_str.encode('utf-8')).decode('utf-8')

    if is_test:
        return f"https://checkout.test.paycom.uz/{encoded}"
    return f"https://checkout.paycom.uz/{encoded}"


# =====================================================
# PAYME SUBSCRIBE API (IN-APP PAYMENTS)
# =====================================================

class PaymeSubscribeAPI:
    """
    Payme Subscribe API uchun mijoz (client).
    Frontendda karta kiritilganda Payme bilan to'g'ridan-to'g'ri ishlash uchun.
    """

    @property
    def api_url(self):
        if settings.PAYME_IS_TEST_MODE:
            return "https://checkout.test.paycom.uz/api"
        return "https://checkout.paycom.uz/api"

    @property
    def headers(self):
        return {
            "X-Auth": settings.PAYME_MERCHANT_ID,
            "Content-Type": "application/json"
        }

    def _request(self, method: str, params: dict):
        """Payme JSON-RPC API ga umumiy so'rov yuborish."""
        payload = {
            "id": _current_time_ms(),
            "method": method,
            "params": params
        }
        
        try:
            logger.info(f"PAYME SUBSCRIBE REQ: {method} - {payload}")
            response = requests.post(self.api_url, json=payload, headers=self.headers, timeout=10)
            data = response.json()
            logger.info(f"PAYME SUBSCRIBE RES: {method} - {data}")
            
            if "error" in data:
                error_msg = data["error"].get("message", "Noma'lum Payme xatosi")
                if isinstance(error_msg, dict):
                    error_msg = error_msg.get("uz") or error_msg.get("en") or str(error_msg)
                raise ValueError(f"Payme xatosi: {error_msg}")
                
            return data.get("result")
        except requests.RequestException as e:
            logger.error(f"PAYME SUBSCRIBE TARMOQ XATOSI: {e}")
            raise ValueError("To'lov tizimi bilan ulanishda xatolik yuz berdi. Iltimos, qayta urinib ko'ring.")

    def create_receipt(self, order: Order) -> str:
        """Kvitansiya (cheque) yaratish. Return: receipt_id"""
        params = {
            "amount": order.amount_in_tiyin,
            "account": {
                "order_id": str(order.id)
            }
        }
        result = self._request("receipts.create", params)
        return result["receipt"]["_id"]

    def create_card(self, number: str, expire: str) -> str:
        """Kartani tokenizatsiya qilish. Return: card_token"""
        params = {
            "card": {
                "number": number.replace(" ", ""),
                "expire": expire.replace("/", "")  # Format: MMYY
            },
            "save": True  # SMS kelishi uchun True bo'lishi kerak
        }
        result = self._request("cards.create", params)
        return result["card"]["token"]

    def get_verify_code(self, token: str) -> str:
        """Kartaga SMS kod yuborish."""
        params = {
            "token": token
        }
        result = self._request("cards.get_verify_code", params)
        # return sent boolean and phone masked
        return result.get("sent", False), result.get("phone", "")

    def verify_code(self, token: str, code: str) -> str:
        """Kiritilgan SMS kodni tasdiqlash."""
        params = {
            "token": token,
            "code": str(code).strip()
        }
        result = self._request("cards.verify", params)
        return result["card"]["token"]

    def pay_receipt(self, receipt_id: str, token: str) -> dict:
        """Tasdiqlangan karta bilan kvitansiyani to'lash."""
        params = {
            "id": receipt_id,
            "token": token
        }
        result = self._request("receipts.pay", params)
        return result["receipt"]
