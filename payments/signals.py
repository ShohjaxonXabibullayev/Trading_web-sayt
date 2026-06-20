"""
To'lov signallari — Order muvaffaqiyatli to'langandan keyin avtomatik ishlar.

Order.status = 'paid' bo'lganda:
1. TradingAccount yaratiladi (Mybox credentials)
2. CompetitionRegistration yaratiladi (musobaqaga ro'yxat)

Xavfsizlik:
- get_or_create bilan idempotentlik ta'minlanadi
- Faqat 'paid' holat signal ni faollashtiradi
- Signal xatosi to'lov jarayonini to'xtatmaydi (try/except)
"""
import logging
import random
import string

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Order
from trading.models import TradingAccount
from competitions.models import Competition, CompetitionRegistration

logger = logging.getLogger('payments.signals')


def _generate_mock_credentials():
    """
    Mybox API o'rnida ishlaydigan mock login/parol generatori.
    Real loyihada bu funksiya Mybox/MT5 Manager API ga almashtiriladi.
    """
    login = ''.join(random.choices(string.digits, k=6))
    password = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
    return f"MB-{login}", password


def _create_trading_account(order: Order) -> TradingAccount:
    """Trading akkaunt yaratish (idempotent)."""
    login_id, password = _generate_mock_credentials()

    account, created = TradingAccount.objects.get_or_create(
        user=order.user,
        challenge=order.challenge,
        defaults={
            'mybox_login': login_id,
            'mybox_password': password,
            'mybox_server': "Mybox-Real-Server-1",
            'status': "active",
        }
    )

    if created:
        logger.info(
            f"SIGNAL: TradingAccount yaratildi. "
            f"User: {order.user}, Login: {login_id}"
        )
    else:
        logger.info(
            f"SIGNAL: TradingAccount allaqachon mavjud. "
            f"User: {order.user}, Login: {account.mybox_login}"
        )

    return account


def _register_for_competition(order: Order):
    """Foydalanuvchini tegishli musobaqaga ro'yxatdan o'tkazish (idempotent)."""
    # Shu tarifni qo'llab-quvvatlaydigan faol musobaqani topish
    competition = Competition.objects.filter(
        challenges=order.challenge,
        status='active',
        is_active=True
    ).order_by('-start_date').first()

    if not competition:
        # Faol musobaqa yo'q bo'lsa, eng yaqin kutilayotganini qidirish
        competition = Competition.objects.filter(
            challenges=order.challenge,
            status='upcoming',
            is_active=True
        ).order_by('start_date').first()

    if competition:
        registration, created = CompetitionRegistration.objects.get_or_create(
            user=order.user,
            competition=competition,
            defaults={
                'challenge': order.challenge,
                'payment_ref': str(order.id),
                'status': 'active',
            }
        )
        if created:
            logger.info(
                f"SIGNAL: Musobaqaga ro'yxatdan o'tdi. "
                f"User: {order.user}, Musobaqa: {competition.title}"
            )
    else:
        logger.warning(
            f"SIGNAL: Mos musobaqa topilmadi. "
            f"Challenge: {order.challenge}, User: {order.user}"
        )


@receiver(post_save, sender=Order)
def handle_order_paid(sender, instance, **kwargs):
    """
    Order 'paid' holatga o'tganda:
    1. Trading akkaunt yaratish
    2. Musobaqaga ro'yxatdan o'tkazish
    
    Bu signal FAQAT Payme PerformTransaction muvaffaqiyatli
    bo'lganda ishlaydi.
    """
    if instance.status != Order.Status.PAID:
        return

    # Har bir qadamni alohida try/except bilan himoyalash
    # Bitta xato boshqa qadamni to'xtatmasligi uchun
    try:
        _create_trading_account(instance)
    except Exception as e:
        logger.error(
            f"SIGNAL XATO: TradingAccount yaratishda xato. "
            f"Order: {instance.id}, Xato: {e}"
        )

    try:
        _register_for_competition(instance)
    except Exception as e:
        logger.error(
            f"SIGNAL XATO: Musobaqaga ro'yxatda xato. "
            f"Order: {instance.id}, Xato: {e}"
        )
