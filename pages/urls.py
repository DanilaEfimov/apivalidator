from django.urls import path

from apivalidator.pages.views import (
    HomeView,
    LoginView,
    DashboardView,
    RulesView,
    PlaygroundView,
    DevicesView,
    ChecksView,
)


urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("login/", LoginView.as_view(), name="login"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("dashboard/rules/", RulesView.as_view(), name="rules-page"),
    path("dashboard/playground/", PlaygroundView.as_view(), name="playground-page"),
    path("dashboard/devices/", DevicesView.as_view(), name="devices-page"),
    path("dashboard/checks/", ChecksView.as_view(), name="checks-page"),
]
