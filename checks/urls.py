from rest_framework.urlpatterns import path

from apivalidator.checks.views import CheckEventView


urlpatterns = [
    path("checks", CheckEventView.as_view(), name="check")
]
