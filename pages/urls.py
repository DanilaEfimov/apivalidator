from django.urls import path

from apivalidator.pages.views import (
    HomeView,
    LoginView,
    DashboardView,
    RulesView,
)


urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("login/", LoginView.as_view(), name="login"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("dashboard/rules/", RulesView.as_view(), name="rules-page"),
]
