from rest_framework import generics, permissions
from rest_framework.views import APIView
from rest_framework.response import Response

from apivalidator.common.throttling import PeerScopedRateThrottle
from apivalidator.checks.models import CheckEvent as CheckEventModel
from apivalidator.checks.serializers import CheckEventSerializer, PlaygroundSerializer
from apivalidator.checks.services import Checker

__all__ = [
    "CheckEventView",
    "PlaygroundAPIView",
]

from apivalidator.dsl.parser import DslSyntaxError


class CheckEventView(generics.ListCreateAPIView):
    """
    the checks of the authenticated peer.
    GET lists the checks the caller has requested, newest first;
    POST checks a raw http request against the rules of the target and stores the result.
    there is no update or delete: the history is append-only
    """
    throttle_classes = [PeerScopedRateThrottle]
    throttle_scope = "checks"
    serializer_class = CheckEventSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """
        the visibility scope of the caller: only the checks they requested.
        :return: queryset of the caller's checks, newest first
        """
        return CheckEventModel.objects.filter(requester=self.request.user).order_by("-timestamp")

    def perform_create(self, serializer):
        """
        called by create() after the client data has passed validation:
        runs the check and saves its result together with the input.
        verdict, reason and snapshot are read-only for the client, so they are passed to save() here
        :param serializer: validated CheckEventSerializer built by create()
        :return: None, the saved event is available as serializer.instance
        """
        dsl_req = Checker.parse_raw_http(serializer.validated_data["request"])
        result = Checker.check(serializer.validated_data["target"], dsl_req)
        serializer.save(
            requester=self.request.user,
            verdict=result.verdict.satisfied,
            reason=result.verdict.what,
            snapshot=result.snapshot,
        )


class PlaygroundAPIView(APIView):
    """

    """
    throttle_classes = [PeerScopedRateThrottle]
    throttle_scope = "playground"

    def post(self, request):
        """

        :param request:
        :return:
        """
        serializer = PlaygroundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            source = serializer.validated_data["source"]
            raw = serializer.validated_data["request"]
            print(repr(raw))
            dsl_request = Checker.parse_raw_http(raw)

            result = Checker.dry_run(source, dsl_request)
            return Response({
                "verdict": result.verdict.satisfied,
                "reason": result.verdict.what,
            })
        except (ValueError, DslSyntaxError) as e:
            return Response({
                "verdict": False,
                "reason": str(e),
            })
