"""
shared fixtures for the peers tests
"""
from dataclasses import dataclass

import pytest

from apivalidator.peers.keys import generate_api_key, hash_secret
from apivalidator.peers.models import Peer


@pytest.fixture(autouse=True)
def pepper(settings):
    """a fixed pepper, so the tests do not depend on the real environment"""
    settings.API_KEY_PEPPER = "test-pepper"


@dataclass
class IssuedKey:
    peer: Peer
    full_key: str
    prefix: str
    secret: str


@pytest.fixture
def issued(db) -> IssuedKey:
    """a saved peer 'alice' together with the raw key that was issued for it"""
    full_key, prefix, secret = generate_api_key()
    peer = Peer.objects.create(name="alice", prefix=prefix, hash=hash_secret(secret))
    return IssuedKey(peer=peer, full_key=full_key, prefix=prefix, secret=secret)
