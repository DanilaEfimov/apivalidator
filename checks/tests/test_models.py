"""
tests for the CheckEvent model: defaults and the protection of the history
"""
import uuid

import pytest
from django.db.models import ProtectedError

from apivalidator.checks.models import CheckEvent

from .conftest import GET_REQUEST

pytestmark = pytest.mark.django_db


@pytest.fixture
def event(requester, target) -> CheckEvent:
    return CheckEvent.objects.create(requester=requester, target=target, request=GET_REQUEST)


def test_defaults(event):
    assert isinstance(event.id, uuid.UUID)
    assert event.verdict is False
    assert event.reason is None
    assert event.snapshot == []
    assert event.timestamp is not None


def test_json_fields_round_trip(event):
    event.reason = ["method is not allowed"]
    event.snapshot = ['only_post := p: method in ["POST"]']
    event.save()

    event.refresh_from_db()

    assert event.reason == ["method is not allowed"]
    assert event.snapshot == ['only_post := p: method in ["POST"]']


def test_related_names(event, requester, target):
    assert list(requester.requested.all()) == [event]
    assert list(target.received.all()) == [event]


def test_peer_with_history_can_not_be_deleted(event, requester):
    # on_delete=PROTECT keeps the history of checks intact
    with pytest.raises(ProtectedError):
        requester.delete()


def test_target_with_history_can_not_be_deleted(event, target):
    with pytest.raises(ProtectedError):
        target.delete()
