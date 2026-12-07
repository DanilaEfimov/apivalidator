from django.urls import path, include

urlpatterns = [
    path("", include("apivalidator.rules.urls")),
]
