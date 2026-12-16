from django.urls import path

from apivalidator.devices.views import (
    TrustRequestFormView,
    TrustRequestApproveView,
    SessionRedeemView,
    LogoutView,
    DeviceListView,
    DeviceRevokeView,
)

urlpatterns = [
    path("approve/", TrustRequestApproveView.as_view(), name="device-approve"),
    path("redeem/", SessionRedeemView.as_view(), name="device-redeem"),
    path("register/", TrustRequestFormView.as_view(), name="device-register"),
    path("logout/", LogoutView.as_view(), name="logout"),

    path("", DeviceListView.as_view(), name="device-list"),
    path("<uuid:device_id>/", DeviceRevokeView.as_view(), name="device-revoke"),
]