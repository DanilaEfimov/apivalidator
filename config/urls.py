from django.urls import path, include

urlpatterns = [
    path("", include("apivalidator.pages.urls")),
    path("", include("apivalidator.peers.urls")),

    path("api/", include("apivalidator.rules.urls")),
    path("api/", include("apivalidator.checks.urls")),
    path("api/devices/", include("apivalidator.devices.urls")),
]