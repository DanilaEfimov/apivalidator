"""Shared fixtures for peer-scoped throttling tests."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIRequestFactory
from rest_framework.throttling import ScopedRateThrottle

from apivalidator.peers.keys import HASH_HEX_LENGTH
from apivalidator.peers.models import Peer


TEST_RATES = {
    "checks": "2/min",
    "playground": "1/min",
    "rules": "3/min",
}


@pytest.fixture(autouse=True)
def throttle_environment(monkeypatch):
    """Use small limits and an empty cache in every test."""
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", TEST_RATES)
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def peer(db) -> Peer:
    """The primary authenticated API peer."""
    return Peer.objects.create(
        name="alice",
        prefix="alice_prefix",
        hash="0" * HASH_HEX_LENGTH,
    )


@pytest.fixture
def other_peer(db) -> Peer:
    """A different API peer, usually sharing the same remote IP."""
    return Peer.objects.create(
        name="bob",
        prefix="bob_prefix",
        hash="1" * HASH_HEX_LENGTH,
    )


@pytest.fixture
def make_request():
    """Build a request with an optional user and an explicit remote IP."""
    factory = APIRequestFactory()

    def _make_request(user=None, ip="192.0.2.10"):
        request = factory.get("/", REMOTE_ADDR=ip)
        if user is not None:
            request.user = user
        return request

    return _make_request
