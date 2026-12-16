from django.urls import path

from apivalidator.devices.views import (
    TrustRequestFormView,
    TrustRequestApproveView,
    SessionRedeemView,
    LogoutView,
)

urlpatterns = [
    path("approve/", TrustRequestApproveView.as_view(), name="device-approve"),
    path("redeem/", SessionRedeemView.as_view(), name="device-redeem"),
    path("register/", TrustRequestFormView.as_view(), name="device-register"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
