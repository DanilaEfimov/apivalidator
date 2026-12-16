from typing import Any

from django.http import HttpRequest, HttpResponseBase
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.views.generic import TemplateView
from django.views import View

from apivalidator.devices.services import has_active_session


class HomeView(TemplateView):
    """

    """
    template_name = "pages/home.html"


class LoginView(View):
    """
    Redirect an authenticated device to the dashboard.
    Otherwise, display the device registration page.
    """

    def get(self, request):
        if has_active_session(request):
            return redirect("dashboard")

        return redirect("device-register")


class DashboardView(TemplateView):
    """

    """
    template_name = "pages/dashboard.html"

    def dispatch(self, request, *args, **kwargs):
        if not has_active_session(request):
            return redirect("login")

        return super().dispatch(request)


class RulesView(TemplateView):
    """
    Display the validation rules management page.
    """

    template_name = "pages/rules.html"

    def dispatch(self, request, *args, **kwargs):
        if not has_active_session(request):
            return redirect("login")
        return super().dispatch(request, *args, **kwargs)


class PlaygroundView(TemplateView):
    """
    Display the rules playground page.
    """

    template_name = "pages/playground.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any):
        if not has_active_session(request):
            return redirect("login")
        return super().dispatch(request, *args, **kwargs)


class DevicesView(TemplateView):
    template_name = "pages/devices.html"

    def dispatch(self, request, *args, **kwargs):
        if not has_active_session(request):
            return redirect("login")

        return super().dispatch(request, *args, **kwargs)


class ChecksView(TemplateView):
    template_name = "pages/checks.html"

    def dispatch(self, request, *args, **kwargs):
        if not has_active_session(request):
            return redirect("login")

        return super().dispatch(request, *args, **kwargs)
