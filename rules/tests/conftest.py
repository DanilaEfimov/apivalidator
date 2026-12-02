"""
shared fixtures for the rules tests
"""

import pytest

from apivalidator.peers.keys import HASH_HEX_LENGTH
from apivalidator.peers.models import Peer
from apivalidator.rules.models import Rule

VALID_SOURCE = 'r := p: method in ["GET"]'


def _create_peer(name: str, prefix: str) -> Peer:
    # the hash content does not matter here, only its length
    return Peer.objects.create(name=name, hash="0" * HASH_HEX_LENGTH, prefix=prefix)


@pytest.fixture
def peer(db) -> Peer:
    """the main peer: the owner of the rules in most tests"""
    return _create_peer("alice", "alice_pfx")


@pytest.fixture
def other_peer(db) -> Peer:
    """a second peer, to check that rules of different owners do not mix"""
    return _create_peer("bob", "bob_pfx")


@pytest.fixture
def make_rule(peer):
    """
    factory: make_rule(name="x") creates and saves a rule of `peer`.
    any field can be overridden by a keyword argument
    """

    def _make(**overrides) -> Rule:
        params = {"name": "limit", "creator": peer, "source": VALID_SOURCE}
        params.update(overrides)
        return Rule.objects.create(**params)

    return _make
