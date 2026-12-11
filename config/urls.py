from django.urls import path, include

urlpatterns = [
    path("", include("apivalidator.rules.urls")),
    path("", include("apivalidator.checks.urls")),
]
