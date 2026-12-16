from django.urls import path

from apivalidator.pages.views import HomeView, LoginView


urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("login/", LoginView.as_view(), name="login")
]
