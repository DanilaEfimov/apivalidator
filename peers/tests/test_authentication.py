import pytest
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory

from apivalidator.peers.authentication import PeerAuthentication

factory = APIRequestFactory()
HEADER = "HTTP_AV_API_KEY"  # how the AV-API-Key header looks in the WSGI environ


def make_request(key: str | None = None) -> Request:
    extra = {} if key is None else {HEADER: key}
    return Request(factory.get("/", **extra))


# every way to send a wrong key; all of them must end in the same 401
BAD_KEYS = {
    "unknown_prefix": lambda i: f"{'0' * 16}{':'}{i.secret}",
    "wrong_secret": lambda i: f"{i.prefix}:wrong-secret",
    "empty_secret": lambda i: f"{i.prefix}:",
    "no_separator": lambda i: i.prefix,
    "secret_only": lambda i: i.secret,
    "extra_part": lambda i: f"{i.full_key}:extra",
    "swapped_parts": lambda i: f"{i.secret}:{i.prefix}",
    "non_ascii_secret": lambda i: f"{i.prefix}:привет",
    "whitespace": lambda i: f" {i.full_key} ",
}


@pytest.mark.django_db
class TestAuthenticate:
    def test_header_name(self):
        assert PeerAuthentication().authenticate_header(None) == "AV-API-Key"

    def test_missing_header_stays_anonymous(self):
        assert PeerAuthentication().authenticate(make_request()) is None

    def test_empty_header_stays_anonymous(self):
        assert PeerAuthentication().authenticate(make_request("")) is None

    def test_valid_key_returns_the_peer(self, issued):
        result = PeerAuthentication().authenticate(make_request(issued.full_key))
        assert result == (issued.peer, None)

    def test_right_peer_among_several(self, issued):
        from apivalidator.peers.keys import generate_api_key, hash_secret
        from apivalidator.peers.models import Peer

        full_key, prefix, secret = generate_api_key()
        bob = Peer.objects.create(name="bob", prefix=prefix, hash=hash_secret(secret))

        peer, _ = PeerAuthentication().authenticate(make_request(full_key))
        assert peer == bob

    @pytest.mark.parametrize("build", BAD_KEYS.values(), ids=BAD_KEYS.keys())
    def test_bad_key_gives_the_same_error(self, issued, build):
        with pytest.raises(AuthenticationFailed) as exc:
            PeerAuthentication().authenticate(make_request(build(issued)))
        assert str(exc.value.detail) == PeerAuthentication.ERROR

    def test_revoked_peer_is_rejected_with_the_same_error(self, issued):
        issued.peer.revoke()
        with pytest.raises(AuthenticationFailed) as exc:
            PeerAuthentication().authenticate(make_request(issued.full_key))
        assert str(exc.value.detail) == PeerAuthentication.ERROR

    def test_key_of_one_peer_does_not_open_another(self, issued):
        from apivalidator.peers.keys import generate_api_key, hash_secret
        from apivalidator.peers.models import Peer

        _, other_prefix, other_secret = generate_api_key()
        Peer.objects.create(name="bob", prefix=other_prefix, hash=hash_secret(other_secret))

        # alice's secret under bob's prefix
        with pytest.raises(AuthenticationFailed):
            PeerAuthentication().authenticate(make_request(f"{other_prefix}:{issued.secret}"))

    def test_changed_pepper_invalidates_keys(self, issued, settings):
        settings.API_KEY_PEPPER = "rotated"
        with pytest.raises(AuthenticationFailed):
            PeerAuthentication().authenticate(make_request(issued.full_key))

    def test_database_stores_hash_not_secret(self, issued):
        issued.peer.refresh_from_db()
        assert issued.secret not in issued.peer.hash
        assert issued.peer.hash != issued.secret
        assert issued.secret not in issued.full_key.split(":")[0]


@api_view(["GET"])
@authentication_classes([PeerAuthentication])
@permission_classes([IsAuthenticated])
def whoami(request):
    return Response({"name": request.user.name})


@pytest.mark.django_db
class TestWithDrfView:
    """the whole chain: authentication class + IsAuthenticated permission"""

    def test_valid_key_gives_200(self, issued):
        response = whoami(factory.get("/", **{HEADER: issued.full_key}))
        assert response.status_code == 200
        assert response.data == {"name": "alice"}

    def test_missing_key_gives_401_not_403(self):
        response = whoami(factory.get("/"))
        assert response.status_code == 401
        assert response["WWW-Authenticate"] == "AV-API-Key"

    def test_wrong_key_gives_401(self, issued):
        response = whoami(factory.get("/", **{HEADER: f"{issued.prefix}:nope"}))
        assert response.status_code == 401

    def test_revoked_key_gives_401(self, issued):
        issued.peer.revoke()
        response = whoami(factory.get("/", **{HEADER: issued.full_key}))
        assert response.status_code == 401
