from rest_framework.urlpatterns import path

from apivalidator.checks.views import CheckEventView, PlaygroundAPIView


urlpatterns = [
    path("checks", CheckEventView.as_view(), name="check"),
    path("playground", PlaygroundAPIView.as_view(), name="playground"),
]
