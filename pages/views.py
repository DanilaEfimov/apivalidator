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

        return TemplateResponse(
            request=request,
            template="devices/register.html",
        )


class DashboardView(TemplateView):
    """

    """
    template_name = "pages/dashboard.html"

    def dispatch(self, request, *args, **kwargs):
        if not has_active_session(request):
            return redirect("login")

        return super().dispatch(request)
