from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    # === Foydalanuvchi endpointlari (JWT himoyalangan) ===
    path('orders/', views.OrderCreateView.as_view(), name='order-create'),
    path('orders/<uuid:pk>/', views.OrderDetailView.as_view(), name='order-detail'),
    path('orders/my/', views.MyOrdersView.as_view(), name='my-orders'),

    # === Payme In-App (Subscribe API) ===
    path('payme/subscribe/init/', views.PaymeSubscribeInitView.as_view(), name='payme-subscribe-init'),
    path('payme/subscribe/verify/', views.PaymeSubscribeVerifyView.as_view(), name='payme-subscribe-verify'),

    # === Payme webhook (Basic Auth himoyalangan) ===
    path('webhooks/payme/', views.PaymeWebhookView.as_view(), name='payme-webhook'),
]
