import time
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

User = get_user_model()

# Barcha testlar uchun ishlatiladigan to'g'ri parol (kamida 8 belgi, raqam, maxsus belgi)
VALID_PASSWORD = "SecurePass1!"


class AuthAPITestCase(TestCase):
    """Barcha auth testlar uchun asosiy sozlamalar."""

    def setUp(self):
        self.client = APIClient()
        self.register_url = reverse("users:register")
        self.login_url = reverse("users:login")
        self.logout_url = reverse("users:logout")
        self.profile_url = reverse("users:profile")

    def _register_payload(self, email="user@example.com", password=VALID_PASSWORD, **kwargs):
        return {
            "email": email,
            "password": password,
            "password_confirm": password,
            **kwargs,
        }

    def _login_payload(self, login, password=VALID_PASSWORD):
        return {"login": login, "password": password}


# ---------- Registration ----------


class RegistrationTests(AuthAPITestCase):
    """Ro'yxatdan o'tish API testlari."""

    def test_register_success_returns_201_and_tokens(self):
        payload = self._register_payload()
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertIn("user", data)
        self.assertEqual(data["user"]["email"], "user@example.com")
        self.assertIn("tokens", data)
        self.assertIn("access", data["tokens"])
        self.assertIn("refresh", data["tokens"])
        self.assertTrue(User.objects.filter(email="user@example.com").exists())

    def test_register_with_phone_success(self):
        payload = self._register_payload(phone="+998901234567")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()["user"]["phone"], "+998901234567")

    def test_register_duplicate_email_returns_400(self):
        payload = self._register_payload(email="same@example.com")
        self.client.post(self.register_url, payload, format="json")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.json())

    def test_register_duplicate_phone_returns_400(self):
        payload1 = self._register_payload(email="first@example.com", phone="+998901111111")
        self.client.post(self.register_url, payload1, format="json")
        payload2 = self._register_payload(email="second@example.com", phone="+998901111111")
        response = self.client.post(self.register_url, payload2, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.json())

    def test_register_weak_password_returns_400(self):
        payload = self._register_payload(password="short", password_confirm="short")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_password_without_special_char_returns_400(self):
        payload = self._register_payload(password="NoSpecial1", password_confirm="NoSpecial1")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_password_mismatch_returns_400(self):
        payload = self._register_payload(password_confirm="OtherPass1!")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.json())

    def test_register_missing_email_returns_400(self):
        payload = self._register_payload()
        del payload["email"]
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_invalid_email_format_returns_400(self):
        payload = self._register_payload(email="not-an-email")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_empty_body_returns_400(self):
        response = self.client.post(self.register_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_invalid_phone_format_returns_400(self):
        payload = self._register_payload(phone="abc-def-ghij")
        response = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


# ---------- Login ----------


class LoginTests(AuthAPITestCase):
    """Login API testlari."""

    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            email="loginuser@example.com",
            password=VALID_PASSWORD,
            phone="+998902223333",
        )

    def test_login_with_email_success_returns_200_and_tokens(self):
        payload = self._login_payload("loginuser@example.com")
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn("tokens", data)
        self.assertEqual(data["user"]["email"], "loginuser@example.com")

    def test_login_with_phone_success(self):
        payload = self._login_payload("+998902223333")
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["user"]["phone"], "+998902223333")

    def test_login_wrong_password_returns_400(self):
        payload = self._login_payload("loginuser@example.com", password="WrongPass1!")
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.json())

    def test_login_email_not_registered_returns_400(self):
        payload = self._login_payload("unknown@example.com")
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("login", response.json())

    def test_login_phone_not_registered_returns_400(self):
        payload = self._login_payload("+998999999999")
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_missing_login_returns_400(self):
        payload = {"password": VALID_PASSWORD}
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("login", response.json())

    def test_login_missing_password_returns_400(self):
        payload = {"login": "loginuser@example.com"}
        response = self.client.post(self.login_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.json())

    def test_login_empty_body_returns_400(self):
        response = self.client.post(self.login_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_sql_like_string_treated_as_plain_text_not_500(self):
        """Login maydonida SQL ga o'xshash matn 500 emas, 400/404 bo'lishi kerak."""
        payload = self._login_payload("' OR '1'='1", password="any")
        response = self.client.post(self.login_url, payload, format="json")
        self.assertIn(response.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_401_UNAUTHORIZED))
        self.assertNotEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)


# ---------- Logout ----------


class LogoutTests(AuthAPITestCase):
    """Logout API testlari."""

    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="logoutuser@example.com", password=VALID_PASSWORD)

    def _get_refresh_token(self):
        response = self.client.post(
            self.login_url,
            self._login_payload("logoutuser@example.com"),
            format="json",
        )
        return response.json()["tokens"]["refresh"]

    def test_logout_success_returns_200(self):
        refresh = self._get_refresh_token()
        response = self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("message", response.json())

    def test_logout_missing_refresh_returns_400(self):
        response = self.client.post(self.logout_url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("refresh", response.json())

    def test_logout_invalid_token_returns_400(self):
        response = self.client.post(
            self.logout_url,
            {"refresh": "invalid.jwt.token"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_same_token_twice_second_call_returns_400(self):
        refresh = self._get_refresh_token()
        self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        response = self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


# ---------- Tezlik va ko'p foydalanuvchi ----------


class AuthPerformanceTests(AuthAPITestCase):
    """Ko'p foydalanuvchi va tezlik: register/login sekinlashmasin."""

    MAX_REGISTER_SECONDS = 3.0   # Bitta register so'rovi uchun maksimal vaqt (sekund)
    MAX_LOGIN_SECONDS = 2.0      # Bitta login so'rovi uchun maksimal vaqt
    BULK_USER_COUNT = 150       # DB da nechta user bo'lganda tezlikni o'lchaymiz

    def setUp(self):
        super().setUp()
        # DB da ko'p user yaratib qo'yamiz (real startup holatiga yaqin)
        for i in range(self.BULK_USER_COUNT):
            User.objects.create_user(
                email=f"bulkuser{i}@example.com",
                password=VALID_PASSWORD,
                phone=f"+998900000{i:03d}" if i < 1000 else None,
            )

    def test_register_response_time_with_many_users_in_db(self):
        """DB da ko'p user bo'lganda ham register tez javob bersin."""
        payload = self._register_payload(email="newuser@perftest.com")
        start = time.perf_counter()
        response = self.client.post(self.register_url, payload, format="json")
        elapsed = time.perf_counter() - start
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertLess(elapsed, self.MAX_REGISTER_SECONDS, f"Register {elapsed:.2f}s > {self.MAX_REGISTER_SECONDS}s")

    def test_login_response_time_with_many_users_in_db(self):
        """DB da ko'p user bo'lganda ham login (email orqali) tez ishlasin."""
        payload = self._login_payload("bulkuser0@example.com")
        start = time.perf_counter()
        response = self.client.post(self.login_url, payload, format="json")
        elapsed = time.perf_counter() - start
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertLess(elapsed, self.MAX_LOGIN_SECONDS, f"Login {elapsed:.2f}s > {self.MAX_LOGIN_SECONDS}s")

    def test_login_by_phone_response_time_with_many_users(self):
        """DB da ko'p user bo'lganda ham login (phone orqali) tez ishlasin."""
        payload = self._login_payload("+998900000050")
        start = time.perf_counter()
        response = self.client.post(self.login_url, payload, format="json")
        elapsed = time.perf_counter() - start
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertLess(elapsed, self.MAX_LOGIN_SECONDS, f"Login by phone {elapsed:.2f}s > {self.MAX_LOGIN_SECONDS}s")


# ---------- Real holat: to'liq flow ----------


class AuthFlowTests(AuthAPITestCase):
    """Real foydalanish: ro'yxatdan o'tish -> login -> logout."""

    def test_full_flow_register_then_login_then_logout(self):
        # 1. Register
        reg = self.client.post(
            self.register_url,
            self._register_payload(email="flow@example.com", phone="+998907770000"),
            format="json",
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        access = reg.json()["tokens"]["access"]
        refresh = reg.json()["tokens"]["refresh"]

        # 2. Login (email bilan)
        login = self.client.post(
            self.login_url,
            self._login_payload("flow@example.com"),
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        refresh2 = login.json()["tokens"]["refresh"]

        # 3. Login (phone bilan) — bir xil user
        login_phone = self.client.post(
            self.login_url,
            self._login_payload("+998907770000"),
            format="json",
        )
        self.assertEqual(login_phone.status_code, status.HTTP_200_OK)
        self.assertEqual(login_phone.json()["user"]["id"], login.json()["user"]["id"])

        # 4. Logout (birinchi refresh)
        out = self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        self.assertEqual(out.status_code, status.HTTP_200_OK)

        # 5. Logout (ikkinchi refresh) ham ishlashi kerak
        out2 = self.client.post(self.logout_url, {"refresh": refresh2}, format="json")
        self.assertEqual(out2.status_code, status.HTTP_200_OK)


# ---------- Profile: ko'rish va o'zgartirish ----------


class ProfileTests(AuthAPITestCase):
    """Profile GET/PUT/PATCH testlari."""

    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            email="profileuser@example.com",
            password=VALID_PASSWORD,
            phone="+998903330000",
            first_name="Profile",
            last_name="User",
        )

    def test_profile_get_without_auth_returns_401(self):
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_get_returns_own_data_no_password(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["email"], "profileuser@example.com")
        self.assertEqual(data["phone"], "+998903330000")
        self.assertEqual(data["first_name"], "Profile")
        self.assertEqual(data["last_name"], "User")
        self.assertIn("id", data)
        self.assertIn("date_joined", data)
        self.assertNotIn("password", data)

    def test_profile_put_success(self):
        self.client.force_authenticate(user=self.user)
        payload = {
            "email": "profileuser@example.com",
            "phone": "+998903339999",
            "first_name": "Updated",
            "last_name": "Name",
        }
        response = self.client.put(self.profile_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["first_name"], "Updated")
        self.assertEqual(data["last_name"], "Name")
        self.assertEqual(data["phone"], "+998903339999")
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Updated")
        self.assertEqual(self.user.phone, "+998903339999")

    def test_profile_put_duplicate_email_returns_400(self):
        User.objects.create_user(email="other@example.com", password=VALID_PASSWORD)
        self.client.force_authenticate(user=self.user)
        payload = {
            "email": "other@example.com",
            "phone": self.user.phone or "",
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
        }
        response = self.client.put(self.profile_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.json())

    def test_profile_put_duplicate_phone_returns_400(self):
        User.objects.create_user(email="other@example.com", password=VALID_PASSWORD, phone="+998904440000")
        self.client.force_authenticate(user=self.user)
        payload = {
            "email": self.user.email,
            "phone": "+998904440000",
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
        }
        response = self.client.put(self.profile_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.json())

    def test_profile_patch_partial_success(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(
            self.profile_url,
            {"first_name": "OnlyFirst"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["first_name"], "OnlyFirst")
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "OnlyFirst")
        self.assertEqual(self.user.last_name, "User")

    def test_profile_patch_invalid_phone_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(self.profile_url, {"phone": "invalid"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.json())

    def test_profile_put_without_auth_returns_401(self):
        response = self.client.put(
            self.profile_url,
            {"email": self.user.email, "phone": "", "first_name": "", "last_name": ""},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_get_with_jwt_token_success(self):
        """Real holat: Login dan token olib Profile GET."""
        login = self.client.post(
            self.login_url,
            self._login_payload("profileuser@example.com"),
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        token = login.json()["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["email"], "profileuser@example.com")


# ---------- Profile tezlik va ko'p foydalanuvchi ----------


class ProfilePerformanceTests(AuthAPITestCase):
    """Profile GET/PATCH yuqori yuklamada sekinlashmasin."""

    MAX_GET_SECONDS = 2.0
    MAX_UPDATE_SECONDS = 2.5
    BULK_USER_COUNT = 120

    def setUp(self):
        super().setUp()
        for i in range(self.BULK_USER_COUNT):
            User.objects.create_user(
                email=f"profilebulk{i}@example.com",
                password=VALID_PASSWORD,
                phone=f"+9989111{i:04d}" if i < 10000 else None,
            )
        self.user = User.objects.get(email="profilebulk0@example.com")

    def test_profile_get_response_time_with_many_users(self):
        """DB da ko'p user bo'lganda ham profilni ko'rish tez."""
        self.client.force_authenticate(user=self.user)
        start = time.perf_counter()
        response = self.client.get(self.profile_url)
        elapsed = time.perf_counter() - start
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertLess(elapsed, self.MAX_GET_SECONDS, f"Profile GET {elapsed:.2f}s > {self.MAX_GET_SECONDS}s")

    def test_profile_patch_response_time_with_many_users(self):
        """DB da ko'p user bo'lganda ham profilni yangilash tez."""
        self.client.force_authenticate(user=self.user)
        start = time.perf_counter()
        response = self.client.patch(
            self.profile_url,
            {"first_name": "Fast"},
            format="json",
        )
        elapsed = time.perf_counter() - start
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertLess(elapsed, self.MAX_UPDATE_SECONDS, f"Profile PATCH {elapsed:.2f}s > {self.MAX_UPDATE_SECONDS}s")


# ---------- Profile real flow ----------


class ProfileFlowTests(AuthAPITestCase):
    """Real holat: ro'yxatdan o'tish -> login -> profil ko'rish -> profil yangilash -> qayta ko'rish."""

    def test_register_login_get_profile_update_profile_get_again(self):
        # 1. Register
        reg = self.client.post(
            self.register_url,
            self._register_payload(email="flowprofile@example.com", phone="+998908880000"),
            format="json",
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        token = reg.json()["tokens"]["access"]

        # 2. Get profile
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        get1 = self.client.get(self.profile_url)
        self.assertEqual(get1.status_code, status.HTTP_200_OK)
        self.assertEqual(get1.json()["phone"], "+998908880000")
        self.assertEqual(get1.json().get("first_name"), "")

        # 3. Update profile (PATCH)
        patch = self.client.patch(
            self.profile_url,
            {"first_name": "Flow", "last_name": "Profile"},
            format="json",
        )
        self.assertEqual(patch.status_code, status.HTTP_200_OK)
        self.assertEqual(patch.json()["first_name"], "Flow")
        self.assertEqual(patch.json()["last_name"], "Profile")

        # 4. Get profile again
        get2 = self.client.get(self.profile_url)
        self.assertEqual(get2.status_code, status.HTTP_200_OK)
        self.assertEqual(get2.json()["first_name"], "Flow")
        self.assertEqual(get2.json()["last_name"], "Profile")
        self.assertEqual(get2.json()["email"], "flowprofile@example.com")


# ---------- Forgot Password ----------

from users.models import PasswordResetRequest
from django.utils import timezone
from datetime import timedelta
from django.core import mail
import jwt
from django.conf import settings

class ForgotPasswordAPITests(AuthAPITestCase):
    """Parol tiklash (Forgot Password) uchun xavfsizlik va mantiq testlari."""

    def setUp(self):
        super().setUp()
        self.request_url = reverse("users:forgot-password-request")
        self.verify_url = reverse("users:forgot-password-verify")
        self.reset_url = reverse("users:forgot-password-reset")
        self.user = User.objects.create_user(
            email="forgot@example.com",
            password=VALID_PASSWORD,
        )

    def test_request_code_success_sends_email(self):
        """1-qadam: mavjud email uchun kod yuborilishi va verify_token qaytishi."""
        payload = {"email": "forgot@example.com"}
        response = self.client.post(self.request_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn("verify_token", data)
        
        # Email yuborilishini tekshiramiz
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["forgot@example.com"])
        
        # DB da qilingan so'rovni tekshiramiz
        self.assertEqual(PasswordResetRequest.objects.count(), 1)

    def test_request_code_unknown_email_returns_200_but_no_token_and_no_email(self):
        """Xavfsizlik: Boshqalar ro'yxatdan o'tgan yoki yo'qligini bila olmasligi uchun bir xil xabar qaytishi, lekin fake bo'lishi."""
        payload = {"email": "unknown@example.com"}
        response = self.client.post(self.request_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("verify_token", response.json())
        self.assertEqual(len(mail.outbox), 0)

    def test_request_cooldown_prevents_spam(self):
        """Xavfsizlik: 2 daqiqa ichida faqat 1 marta kod so'rash mumkin (spam limit/brute-force himoya)."""
        payload = {"email": "forgot@example.com"}
        self.client.post(self.request_url, payload, format="json")
        
        # Qayta so'rash
        response2 = self.client.post(self.request_url, payload, format="json")
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Yangi kodni", str(response2.json().get("email", "")))
        self.assertEqual(len(mail.outbox), 1)

    def test_verify_code_success_returns_reset_token(self):
        """2-qadam: To'g'ri kod bilan verify qilish reset_token qaytaradi."""
        code = "123456"
        from django.contrib.auth.hashers import make_password
        PasswordResetRequest.objects.create(
            user=self.user,
            code_hash=make_password(code),
            expires_at=timezone.now() + timedelta(minutes=5)
        )
        exp = int((timezone.now() + timedelta(minutes=5)).timestamp())
        verify_token = jwt.encode({"user_id": self.user.id, "type": "password_verify", "exp": exp}, settings.SECRET_KEY, algorithm="HS256")
        
        payload = {"verify_token": verify_token, "code": code}
        response = self.client.post(self.verify_url, payload, format="json")
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("reset_token", response.json())

    def test_verify_code_wrong_code_returns_400(self):
        """Xavfsizlik: Noto'g'ri kod bilan parolni tasdiqlab bo'lmaydi."""
        code = "111111"
        from django.contrib.auth.hashers import make_password
        PasswordResetRequest.objects.create(
            user=self.user,
            code_hash=make_password("999999"),
            expires_at=timezone.now() + timedelta(minutes=5)
        )
        exp = int((timezone.now() + timedelta(minutes=5)).timestamp())
        verify_token = jwt.encode({"user_id": self.user.id, "type": "password_verify", "exp": exp}, settings.SECRET_KEY, algorithm="HS256")
        
        payload = {"verify_token": verify_token, "code": code}
        response = self.client.post(self.verify_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_verify_code_expired_token_returns_400(self):
        """Xavfsizlik: Vaqti o'tgan (puddati tugagan) token qaytaradi."""
        exp = int((timezone.now() - timedelta(minutes=10)).timestamp())
        verify_token = jwt.encode({"user_id": self.user.id, "type": "password_verify", "exp": exp}, settings.SECRET_KEY, algorithm="HS256")
        payload = {"verify_token": verify_token, "code": "123456"}
        response = self.client.post(self.verify_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reset_password_success(self):
        """3-qadam: Haqiqiy reset_token bilan parolni daxlsiz yangilash."""
        exp = int((timezone.now() + timedelta(minutes=5)).timestamp())
        reset_token = jwt.encode({"user_id": self.user.id, "type": "password_reset", "exp": exp}, settings.SECRET_KEY, algorithm="HS256")
        
        payload = {
            "reset_token": reset_token,
            "new_password": "NewSecurePass1!",
            "new_password_confirm": "NewSecurePass1!"
        }
        response = self.client.post(self.reset_url, payload, format="json")
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewSecurePass1!"))
        
    def test_reset_password_with_wrong_type_token(self):
        """Xavfsizlik: reset_token o'rniga verify_token ishlatsa ruxsat yo'q."""
        exp = int((timezone.now() + timedelta(minutes=5)).timestamp())
        verify_token = jwt.encode({"user_id": self.user.id, "type": "password_verify", "exp": exp}, settings.SECRET_KEY, algorithm="HS256")
        
        payload = {
            "reset_token": verify_token,
            "new_password": "NewSecurePass1!",
            "new_password_confirm": "NewSecurePass1!"
        }
        response = self.client.post(self.reset_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

class ForgotPasswordPerformanceTests(AuthAPITestCase):
    """Forgot password tizimiga ko'p yuklama tushganda sekinlashmasligini o'lchash."""
    
    BULK_USER_COUNT = 150
    MAX_RESPONSE_SECONDS = 1.5

    def setUp(self):
        super().setUp()
        self.request_url = reverse("users:forgot-password-request")
        
        for i in range(self.BULK_USER_COUNT):
            User.objects.create_user(
                email=f"load_user{i}@example.com",
                password=VALID_PASSWORD,
            )

    def test_request_response_time_under_load(self):
        """DB da ko'p foydalanuvchi bo'lsa ham kod yuborish o'z vaqtida (tez) qaytishi kerak."""
        payload = {"email": "load_user0@example.com"}
        
        import time
        start = time.perf_counter()
        response = self.client.post(self.request_url, payload, format="json")
        elapsed = time.perf_counter() - start
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertLess(elapsed, self.MAX_RESPONSE_SECONDS, f"Yuklama ostida {elapsed:.2f}s > {self.MAX_RESPONSE_SECONDS}s")

