"""
shared fixtures for the checks tests
"""
import pytest

from apivalidator.peers.keys import HASH_HEX_LENGTH
from apivalidator.peers.models import Peer
from apivalidator.rules.models import Rule

# a request that every sample rule below can be checked against
GET_REQUEST = "GET /api/users?id=1 HTTP/1.1\nHost: example.com\n\n"
POST_REQUEST = 'POST /api/users HTTP/1.1\nHost: example.com\nContent-Length: 15\n\n{"name": "bob"}'

# one satisfied and one violated rule for GET_REQUEST
RULE_GET_ONLY = 'only_get := p: method in ["GET"]'
RULE_POST_ONLY = 'only_post := p: method in ["POST"]'


@pytest.fixture(autouse=True)
def pepper(settings):
    """a fixed pepper, so the tests do not depend on the real environment"""
    settings.API_KEY_PEPPER = "test-pepper"


def _create_peer(name: str, prefix: str) -> Peer:
    # the hash content does not matter here, only its length
    return Peer.objects.create(name=name, hash="0" * HASH_HEX_LENGTH, prefix=prefix)


@pytest.fixture
def requester(db) -> Peer:
    """the peer that asks for checks"""
    return _create_peer("alice", "alice_pfx")


@pytest.fixture
def target(db) -> Peer:
    """the peer whose rules requests are checked against"""
    return _create_peer("bob", "bob_pfx")


@pytest.fixture
def stranger(db) -> Peer:
    """a third peer, to check that rules and checks of different peers do not mix"""
    return _create_peer("carol", "carol_pfx")


@pytest.fixture
def make_rule(db):
    """
    factory: make_rule(owner, source) creates and saves a rule of `owner`.
    the name is unique per owner, so pass name=... when an owner needs several rules
    """
    counter = iter(range(1, 1000))

    def _make(owner: Peer, source: str, **overrides) -> Rule:
        params = {"name": f"rule{next(counter)}", "creator": owner, "source": source}
        params.update(overrides)
        return Rule.objects.create(**params)

    return _make
