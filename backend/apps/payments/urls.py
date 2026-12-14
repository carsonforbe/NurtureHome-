from django.urls import path

from .views import (
    InitializePaymentView,
    MyPaymentDetailView,
    MyPaymentListView,
    PesacoreWebhookView,
    VerifyPaymentView,
)

urlpatterns = [
    path("", MyPaymentListView.as_view(), name="payments-list"),
    path("initialize", InitializePaymentView.as_view(), name="payments-initialize"),
    path("webhook/pesacore", PesacoreWebhookView.as_view(), name="payments-pesacore-webhook"),
    path("<str:reference>/verify", VerifyPaymentView.as_view(), name="payments-verify"),
    path("<str:reference>", MyPaymentDetailView.as_view(), name="payments-detail"),
]
