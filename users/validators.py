"""
users/validators.py

SOLID tamoyillari:
  - S (Single Responsibility): Har bir class faqat bitta ish qiladi.
  - O (Open/Closed): Yangi identifier turi qo'shilsa IdentifierDetector ni o'zgartirmasdan kengaytirish mumkin.
  - I (Interface Segregation): PasswordValidator alohida, IdentifierDetector alohida.
"""
import re
from enum import Enum
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Regexlar — bitta joyda, oson o'zgartirish uchun
# ---------------------------------------------------------------------------
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")

# O'zbekiston formati: +998 XX XXX XX XX (bo'sh joy va tire ruxsat)
PHONE_REGEX = re.compile(r"^\+998[\s\-]?\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}$")

PASSWORD_REGEX = re.compile(
    r"^(?=.*[A-Za-z])(?=.*\d)(?=.*[@$!%*#?&])[A-Za-z\d@$!%*#?&]{8,}$"
)


# ---------------------------------------------------------------------------
# Natija turi
# ---------------------------------------------------------------------------
class IdentifierType(str, Enum):
    EMAIL = "email"
    PHONE = "phone"


@dataclass(frozen=True)
class DetectionResult:
    """detect() funksiyasi qaytaradigan natija."""
    identifier_type: IdentifierType
    normalized: str          # Standartlashtirilgan qiymat (email lower, phone +998...)


# ---------------------------------------------------------------------------
# Identifier aniqlovchi  (S — faqat "email yoki telefon" aniqlanadi)
# ---------------------------------------------------------------------------
class IdentifierDetector:
    """
    Kiruvchi matnni email yoki O'zbekiston telefon raqami sifatida aniqlaydi.
    Xato bo'lsa foydalanuvchiga tushunarli ValueError chiqaradi.
    """

    @classmethod
    def detect(cls, raw: str) -> DetectionResult:
        value = (raw or "").strip()

        if not value:
            raise ValueError("Email pochta manzili yoki telefon raqamini kiriting.")

        # "@" belgisi bor → email urinish
        if "@" in value:
            return cls._as_email(value)

        # Faqat raqamlar + bo'sh joy + tire + "+" → telefon urinish
        if cls._is_phone_like(value):
            return cls._as_phone(value)

        # Ikkalasi ham emas — tushunarli xato
        raise ValueError(
            "Noto'g'ri format kiritildi. "
            "Email uchun: misol@gmail.com | "
            "Telefon uchun: 90 123 45 67"
        )

    @staticmethod
    def _is_phone_like(value: str) -> bool:
        """Raqam, +, bo'sh joy, tiredan iborat bo'lsa telefon deb hisoblanadi."""
        stripped = value.replace(" ", "").replace("-", "").lstrip("+")
        return stripped.isdigit()

    @staticmethod
    def _as_email(value: str) -> DetectionResult:
        normalized = value.lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError(
                "Email pochta manzili noto'g'ri formatda. Masalan: misol@gmail.com"
            )
        return DetectionResult(identifier_type=IdentifierType.EMAIL, normalized=normalized)

    @staticmethod
    def _as_phone(value: str) -> DetectionResult:
        cleaned = value.replace(" ", "").replace("-", "")
        if cleaned.startswith("+998"):
            normalized = value
        elif cleaned.startswith("998"):
            normalized = f"+{value}"
        else:
            normalized = f"+998{value}"

        if not PHONE_REGEX.match(normalized):
            raise ValueError(
                "Telefon raqami noto'g'ri formatda. "
                "Masalan: 90 123 45 67 yoki +998 90 123 45 67"
            )
        return DetectionResult(identifier_type=IdentifierType.PHONE, normalized=normalized)


# ---------------------------------------------------------------------------
# Parol tekshiruvi  (S — faqat parol kuchi)
# ---------------------------------------------------------------------------
class PasswordValidator:
    """Parol kuchini tekshiradi. Xato bo'lsa ValueError chiqaradi."""

    @staticmethod
    def validate(value: str) -> None:
        if not value:
            raise ValueError("Parol kiritish majburiy.")
        if not PASSWORD_REGEX.match(value):
            raise ValueError(
                "Parol kamida 8 belgi bo'lishi, kamida bitta harf, "
                "bitta raqam va bitta maxsus belgi (@$!%*#?&) bo'lishi kerak."
            )
