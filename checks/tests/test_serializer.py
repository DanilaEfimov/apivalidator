"""
tests for CheckEventSerializer: input validation and the read-only fields
"""
from types import SimpleNamespace

import pytest

from apivalidator.checks.serializers import CheckEventSerializer
from apivalidator.dsl.limits import MAX_REQUEST_LEN

from .conftest import GET_REQUEST

pytestmark = pytest.mark.django_db


@pytest.fixture
def make_serializer(requester):
    """factory: the serializer as the view builds it, with the caller in the context"""

    def _make(**data):
        context = {"request": SimpleNamespace(user=requester)}
        return CheckEventSerializer(data=data, context=context)

    return _make


def test_valid_input(make_serializer, target):
    serializer = make_serializer(target=target.pk, request=GET_REQUEST)

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["target"] == target
    assert serializer.validated_data["request"] == GET_REQUEST


def test_target_is_required(make_serializer):
    serializer = make_serializer(request=GET_REQUEST)

    assert not serializer.is_valid()
    assert "target" in serializer.errors


def test_request_is_required(make_serializer, target):
    serializer = make_serializer(target=target.pk)

    assert not serializer.is_valid()
    assert "request" in serializer.errors


def test_unknown_target_is_rejected(make_serializer):
    serializer = make_serializer(target="nobody", request=GET_REQUEST)

    assert not serializer.is_valid()
    assert "target" in serializer.errors


def test_peer_can_not_check_itself(make_serializer, requester):
    serializer = make_serializer(target=requester.pk, request=GET_REQUEST)

    assert not serializer.is_valid()
    assert serializer.errors["target"] == ["target can not match a requester"]


def test_request_of_exactly_max_length_is_accepted(make_serializer, target):
    head = "GET /"
    tail = " HTTP/1.1\nHost: h\n\n"
    raw = head + "a" * (MAX_REQUEST_LEN - len(head) - len(tail)) + tail
    assert len(raw) == MAX_REQUEST_LEN

    serializer = make_serializer(target=target.pk, request=raw)

    assert serializer.is_valid(), serializer.errors


def test_too_long_request_is_rejected(make_serializer, target):
    raw = GET_REQUEST + " " * MAX_REQUEST_LEN

    serializer = make_serializer(target=target.pk, request=raw)

    assert not serializer.is_valid()
    assert "request" in serializer.errors


@pytest.mark.parametrize("raw, fragment", [
    ("hello world", "incomplete"),                                   # ValueError from our code
    ("GET /a HTTP/1.1\n\n", "Host"),                                 # h11.ProtocolError
    ("POST /a HTTP/1.1\nHost: h\nContent-Length: 3\n\n{x}", "invalid http request"),  # bad json
])
def test_unparsable_request_is_rejected_with_a_readable_message(make_serializer, target, raw, fragment):
    serializer = make_serializer(target=target.pk, request=raw)

    assert not serializer.is_valid()
    message = serializer.errors["request"][0]
    assert message.startswith("invalid http request")
    assert fragment in message


def test_server_side_fields_are_ignored_in_the_input(make_serializer, target, requester):
    serializer = make_serializer(
        target=target.pk,
        request=GET_REQUEST,
        verdict=True,
        reason=["fake"],
        snapshot=["fake"],
        requester=target.pk,
    )

    assert serializer.is_valid(), serializer.errors
    assert set(serializer.validated_data) == {"target", "request"}


def test_output_fields(make_serializer):
    assert set(make_serializer().fields) == {"target", "verdict", "reason", "snapshot", "request"}
