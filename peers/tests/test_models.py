import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apivalidator.peers.models import Peer, validate_peer_name


@pytest.mark.parametrize(
    "name",
    ["a", "ab", "A1", "a.b", "a_b-c", "user.name-1", "a" * 32],
)
def test_valid_names(name):
    validate_peer_name(name)  # must not raise


@pytest.mark.parametrize(
    "name",
    ["", "a" * 33, ".a", "a.", "-a", "a-", "_a", "a b", "a\n", "a/b", "ü", "имя"],
)
def test_invalid_names(name):
    with pytest.raises(ValidationError):
        validate_peer_name(name)


@pytest.mark.django_db
class TestPeer:
    def test_str_is_name(self):
        assert str(Peer(name="alice")) == "alice"

    def test_acts_as_authenticated_user(self):
        peer = Peer(name="alice")
        assert peer.is_authenticated is True
        assert peer.is_anonymous is False

    def test_active_by_default(self):
        peer = Peer.objects.create(name="alice", prefix="p1", hash="h")
        assert peer.is_active
        assert peer.revoked_at is None

    def test_revoke(self):
        peer = Peer.objects.create(name="alice", prefix="p1", hash="h")
        peer.revoke()
        peer.refresh_from_db()
        assert not peer.is_active
        assert peer.revoked_at is not None

    def test_revoke_twice_keeps_first_time(self):
        peer = Peer.objects.create(name="alice", prefix="p1", hash="h")
        peer.revoke()
        first = peer.revoked_at
        peer.revoke()
        assert peer.revoked_at == first

    def test_name_is_unique_case_insensitively(self):
        Peer.objects.create(name="alice", prefix="p1", hash="h")
        with pytest.raises(IntegrityError), transaction.atomic():
            Peer.objects.create(name="Alice", prefix="p2", hash="h")

    def test_prefix_is_unique(self):
        Peer.objects.create(name="alice", prefix="p1", hash="h")
        with pytest.raises(IntegrityError), transaction.atomic():
            Peer.objects.create(name="bob", prefix="p1", hash="h")

    def test_full_clean_rejects_bad_name(self):
        peer = Peer(name="a b", prefix="p1", hash="h")
        with pytest.raises(ValidationError) as exc:
            peer.full_clean()
        assert "name" in exc.value.message_dict
