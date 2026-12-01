import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apivalidator.peers.authentication import PeerAuthentication
from apivalidator.peers.models import Peer

KEY_RE = re.compile(r"[0-9a-f]{16}:[A-Za-z0-9_-]+")


def run(*args) -> str:
    out = StringIO()
    call_command("create_peer", *args, stdout=out)
    return out.getvalue()


def extract_key(output: str) -> str:
    match = KEY_RE.search(output)
    assert match, f"no api key in the output: {output!r}"
    return match.group(0)


@pytest.mark.django_db
class TestCreatePeer:
    def test_creates_a_peer_and_prints_a_key(self):
        output = run("alice")
        assert Peer.objects.filter(name="alice").exists()
        extract_key(output)

    def test_printed_key_authenticates_the_new_peer(self):
        key = extract_key(run("alice"))
        request = Request(APIRequestFactory().get("/", HTTP_AV_API_KEY=key))
        peer, _ = PeerAuthentication().authenticate(request)
        assert peer.name == "alice"

    def test_only_the_hash_is_stored(self):
        key = extract_key(run("alice"))
        prefix, _, secret = key.partition(":")
        peer = Peer.objects.get(name="alice")
        assert peer.prefix == prefix
        assert secret not in peer.hash
        assert key not in {peer.name, peer.prefix, peer.hash}
        assert len(peer.hash) == 64

    def test_each_run_issues_a_different_key(self):
        assert extract_key(run("alice")) != extract_key(run("bob"))

    @pytest.mark.parametrize("name", ["a b", ".a", "a" * 33, "имя"])
    def test_invalid_name_gives_command_error(self, name):
        with pytest.raises(CommandError):
            run(name)
        assert not Peer.objects.exists()

    def test_duplicate_name_gives_command_error(self):
        run("alice")
        with pytest.raises(CommandError):
            run("alice")

    def test_name_clash_ignoring_case_gives_command_error(self):
        run("alice")
        with pytest.raises(CommandError):
            run("Alice")
        # no queries after this point: on old Django the failed insert
        # leaves the test transaction in a broken state
