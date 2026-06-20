from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("change-password/", views.ChangePasswordView.as_view(), name="change-password"),
    path("forgot-password/request/", views.ForgotPasswordRequestView.as_view(), name="forgot-password-request"),
    path("forgot-password/verify/", views.ForgotPasswordVerifyView.as_view(), name="forgot-password-verify"),
    path("forgot-password/reset/", views.ForgotPasswordResetView.as_view(), name="forgot-password-reset"),
]
