"""Unit tests for PeerScopedRateThrottle."""

from types import SimpleNamespace

import pytest

from apivalidator.common.throttling import PeerScopedRateThrottle


SCOPES = [
    ("checks", 2),
    ("playground", 1),
    ("rules", 3),
]


def allow(request, scope):
    """Run one request through a fresh throttle configured for a view scope."""
    throttle = PeerScopedRateThrottle()
    view = SimpleNamespace(throttle_scope=scope)
    return throttle.allow_request(request, view), throttle


@pytest.mark.parametrize("scope, limit", SCOPES)
def test_uses_the_scope_and_rate_configured_by_the_view(scope, limit, peer, make_request):
    request = make_request(user=peer)

    allowed, throttle = allow(request, scope)

    assert allowed is True
    assert throttle.scope == scope
    assert throttle.rate == f"{limit}/min"
    assert throttle.num_requests == limit
    assert throttle.duration == 60


@pytest.mark.parametrize("scope, limit", SCOPES)
def test_allows_exactly_the_configured_number_of_requests(
    scope, limit, peer, make_request
):
    request = make_request(user=peer)

    for _ in range(limit):
        allowed, _ = allow(request, scope)
        assert allowed is True

    allowed, _ = allow(request, scope)
    assert allowed is False


@pytest.mark.parametrize("scope, limit", SCOPES)
def test_different_peers_have_independent_limits(
    scope, limit, peer, other_peer, make_request
):
    alice_request = make_request(user=peer, ip="192.0.2.10")
    bob_request = make_request(user=other_peer, ip="192.0.2.10")

    for _ in range(limit):
        assert allow(alice_request, scope)[0] is True

    assert allow(alice_request, scope)[0] is False
    assert allow(bob_request, scope)[0] is True


def test_authenticated_peer_is_identified_by_database_identity_not_ip(
    peer, make_request
):
    first_ip = make_request(user=peer, ip="192.0.2.10")
    second_ip = make_request(user=peer, ip="198.51.100.20")

    assert allow(first_ip, "playground")[0] is True
    assert allow(second_ip, "playground")[0] is False


def test_anonymous_requests_are_limited_by_remote_ip(make_request):
    first_request = make_request(ip="192.0.2.10")
    same_ip_request = make_request(ip="192.0.2.10")
    another_ip_request = make_request(ip="198.51.100.20")

    assert allow(first_request, "playground")[0] is True
    assert allow(same_ip_request, "playground")[0] is False
    assert allow(another_ip_request, "playground")[0] is True


def test_authenticated_and_anonymous_clients_use_separate_identifiers(
    peer, make_request
):
    authenticated = make_request(user=peer, ip="192.0.2.10")
    anonymous = make_request(ip="192.0.2.10")

    assert allow(authenticated, "playground")[0] is True
    assert allow(anonymous, "playground")[0] is True


def test_different_scopes_have_independent_counters(peer, make_request):
    request = make_request(user=peer)

    assert allow(request, "checks")[0] is True
    assert allow(request, "playground")[0] is True
    assert allow(request, "checks")[0] is True
    assert allow(request, "checks")[0] is False
    assert allow(request, "playground")[0] is False


def test_wait_returns_positive_seconds_after_limit_is_exceeded(
    peer, make_request
):
    request = make_request(user=peer)

    allowed, _ = allow(request, "playground")
    assert allowed is True

    blocked, throttle = allow(request, "playground")
    assert blocked is False
    assert 0 < throttle.wait() <= 60


def test_request_becomes_available_after_the_window_expires(
    peer, make_request, monkeypatch
):
    request = make_request(user=peer)
    now = [100.0]

    first = PeerScopedRateThrottle()
    first.timer = lambda: now[0]
    assert first.allow_request(request, SimpleNamespace(throttle_scope="playground")) is True

    blocked = PeerScopedRateThrottle()
    blocked.timer = lambda: now[0]
    assert blocked.allow_request(request, SimpleNamespace(throttle_scope="playground")) is False

    now[0] += 61
    after_window = PeerScopedRateThrottle()
    after_window.timer = lambda: now[0]
    assert after_window.allow_request(
        request, SimpleNamespace(throttle_scope="playground")
    ) is True


def test_missing_scope_does_not_apply_throttling(peer, make_request):
    request = make_request(user=peer)
    throttle = PeerScopedRateThrottle()

    assert throttle.allow_request(request, SimpleNamespace()) is True
