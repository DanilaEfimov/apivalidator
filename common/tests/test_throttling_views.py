"""Integration tests for PeerScopedRateThrottle in DRF views."""

import pytest
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from apivalidator.common.throttling import PeerScopedRateThrottle


class ProbeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PeerScopedRateThrottle]

    def get(self, request):
        return Response({"ok": True})


class ChecksProbeView(ProbeView):
    throttle_scope = "checks"


class PlaygroundProbeView(ProbeView):
    throttle_scope = "playground"


class RulesProbeView(ProbeView):
    throttle_scope = "rules"


@pytest.fixture
def call_view():
    factory = APIRequestFactory()

    def _call(view_class, user=None, ip="192.0.2.10"):
        request = factory.get("/", REMOTE_ADDR=ip)
        if user is not None:
            force_authenticate(request, user=user)
        return view_class.as_view()(request)

    return _call


@pytest.mark.parametrize(
    "view_class, limit",
    [
        (ChecksProbeView, 2),
        (PlaygroundProbeView, 1),
        (RulesProbeView, 3),
    ],
)
def test_drf_returns_429_after_the_scope_limit(
    view_class, limit, peer, call_view
):
    responses = [call_view(view_class, user=peer) for _ in range(limit + 1)]

    assert [response.status_code for response in responses] == [
        *([200] * limit),
        429,
    ]
    assert "detail" in responses[-1].data


def test_two_peers_do_not_share_a_view_limit(peer, other_peer, call_view):
    assert call_view(PlaygroundProbeView, user=peer).status_code == 200
    assert call_view(PlaygroundProbeView, user=other_peer).status_code == 200
    assert call_view(PlaygroundProbeView, user=peer).status_code == 429
    assert call_view(PlaygroundProbeView, user=other_peer).status_code == 429


def test_scopes_are_independent_inside_drf_views(peer, call_view):
    assert call_view(PlaygroundProbeView, user=peer).status_code == 200
    assert call_view(ChecksProbeView, user=peer).status_code == 200
    assert call_view(RulesProbeView, user=peer).status_code == 200


def test_anonymous_clients_are_throttled_by_remote_ip(call_view):
    assert call_view(PlaygroundProbeView, ip="192.0.2.10").status_code == 200
    assert call_view(PlaygroundProbeView, ip="192.0.2.10").status_code == 429
    assert call_view(PlaygroundProbeView, ip="198.51.100.20").status_code == 200
