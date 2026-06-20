from django.urls import path
from . import views

app_name = "trading"

urlpatterns = [
    path('challenges/', views.ChallengeListView.as_view(), name='challenge-list'),
    path('accounts/my-accounts/', views.UserTradingAccountListView.as_view(), name='my-trading-accounts'),
]
