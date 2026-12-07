import json

from django.views import View
from django.http.request import HttpRequest
from django.http.response import HttpResponse
from rest_framework import status


class RuleView(View):
    """

    """

    def get(self, requets: HttpRequest) -> HttpResponse:
        """

        :param requets:
        :return:
        """
        return HttpResponse({"hello, rule view get"}, status=status.HTTP_200_OK)

    def post(self, request: HttpRequest) -> HttpResponse:
        """

        :param request:
        :return:
        """
        data = json.loads(request.body)
        print(data)
        return HttpResponse(json.dumps(data), content_type="application/json")
