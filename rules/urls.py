from http.client import HTTPResponse

from django.urls import path, include
from django.http.response import HttpResponse

from apivalidator.rules.views import RuleView

app_name = "rules"

urlpatterns = [
    path("", lambda request: HttpResponse("Hello, http!")),
    path("new/", RuleView.as_view()),
]
