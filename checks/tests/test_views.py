"""
tests for CheckEventView: POST runs a check and stores it, GET lists the caller's history.
the view is called directly through a request factory, so the tests do not depend on urls.py
"""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from apivalidator.checks.models import CheckEvent
from apivalidator.checks.views import CheckEventView
from apivalidator.peers.keys import generate_api_key, hash_secret
from apivalidator.peers.models import Peer

from .conftest import GET_REQUEST, POST_REQUEST, RULE_GET_ONLY, RULE_POST_ONLY

pytestmark = pytest.mark.django_db

factory = APIRequestFactory()
view = CheckEventView.as_view()


def post(user, data):
    request = factory.post("/checks", data, format="json")
    if user is not None:
        force_authenticate(request, user=user)
    return view(request)


def get(user):
    request = factory.get("/checks")
    if user is not None:
        force_authenticate(request, user=user)
    return view(request)


# ---------------------------------------------------------------- POST

def test_post_satisfied_check(requester, target, make_rule):
    make_rule(target, RULE_GET_ONLY)

    response = post(requester, {"target": target.pk, "request": GET_REQUEST})

    assert response.status_code == 201
    assert response.data["verdict"] is True
    assert response.data["target"] == target.pk
    assert response.data["request"] == GET_REQUEST
    assert response.data["snapshot"] == [RULE_GET_ONLY]


def test_post_violated_check(requester, target, make_rule):
    make_rule(target, RULE_POST_ONLY)

    response = post(requester, {"target": target.pk, "request": GET_REQUEST})

    # a violated rule is a normal answer of the api, not an error
    assert response.status_code == 201
    assert response.data["verdict"] is False
    assert response.data["snapshot"] == [RULE_POST_ONLY]


def test_post_to_a_target_without_rules_is_satisfied(requester, target):
    response = post(requester, {"target": target.pk, "request": GET_REQUEST})

    assert response.status_code == 201
    assert response.data["verdict"] is True
    assert response.data["reason"] == ["target has no active rules"]
    assert response.data["snapshot"] == []


def test_post_with_a_json_body_in_the_checked_request(requester, target, make_rule):
    make_rule(target, 'has_name := p: body.name == "bob"')

    response = post(requester, {"target": target.pk, "request": POST_REQUEST})

    assert response.status_code == 201
    assert response.data["verdict"] is True


def test_post_stores_the_event_with_the_caller_as_requester(requester, target, make_rule):
    make_rule(target, RULE_POST_ONLY)

    post(requester, {"target": target.pk, "request": GET_REQUEST})

    event = CheckEvent.objects.get()
    assert event.requester == requester
    assert event.target == target
    assert event.request == GET_REQUEST
    assert event.verdict is False
    assert event.snapshot == [RULE_POST_ONLY]
    assert event.reason  # the reason of the violation is stored


def test_snapshot_keeps_the_rules_as_they_were_at_check_time(requester, target, make_rule):
    rule = make_rule(target, RULE_GET_ONLY)
    post(requester, {"target": target.pk, "request": GET_REQUEST})

    rule.set_source(RULE_POST_ONLY)

    assert CheckEvent.objects.get().snapshot == [RULE_GET_ONLY]


def test_client_can_not_set_server_side_fields(requester, target, stranger, make_rule):
    make_rule(target, RULE_POST_ONLY)

    response = post(requester, {
        "target": target.pk,
        "request": GET_REQUEST,
        "verdict": True,
        "reason": ["fake"],
        "snapshot": ["fake"],
        "requester": stranger.pk,
    })

    assert response.status_code == 201
    event = CheckEvent.objects.get()
    assert event.requester == requester
    assert event.verdict is False
    assert event.snapshot == [RULE_POST_ONLY]
    assert event.reason != ["fake"]


def test_post_does_not_use_the_headers_of_the_call_itself(requester, target, make_rule):
    # the rule looks at the checked request, not at the request to /checks
    make_rule(target, 'no_key := p: not exists(header("av-api-key"))')

    response = post(requester, {"target": target.pk, "request": GET_REQUEST})

    assert response.status_code == 201
    assert response.data["verdict"] is True


@pytest.mark.parametrize("payload, field", [
    ({"request": GET_REQUEST}, "target"),
    ({"target": "bob"}, "request"),
    ({"target": "nobody", "request": GET_REQUEST}, "target"),
    ({"target": "alice", "request": GET_REQUEST}, "target"),      # a peer checks itself
    ({"target": "bob", "request": "hello world"}, "request"),
    ({"target": "bob", "request": "GET /a HTTP/1.1\n\n"}, "request"),
])
def test_invalid_input_gives_400_and_stores_nothing(requester, target, payload, field):
    response = post(requester, payload)

    assert response.status_code == 400
    assert field in response.data
    assert CheckEvent.objects.count() == 0


# ---------------------------------------------------------------- authentication

def test_anonymous_post_gives_401(target):
    response = post(None, {"target": target.pk, "request": GET_REQUEST})

    assert response.status_code == 401
    assert CheckEvent.objects.count() == 0


def test_anonymous_get_gives_401():
    assert get(None).status_code == 401


def test_post_with_a_real_api_key(target):
    full_key, prefix, secret = generate_api_key()
    Peer.objects.create(name="dave", prefix=prefix, hash=hash_secret(secret))

    request = factory.post(
        "/checks", {"target": target.pk, "request": GET_REQUEST},
        format="json", HTTP_AV_API_KEY=full_key,
    )
    response = view(request)

    assert response.status_code == 201
    assert CheckEvent.objects.get().requester_id == "dave"


def test_post_with_a_wrong_api_key_gives_401(target):
    request = factory.post(
        "/checks", {"target": target.pk, "request": GET_REQUEST},
        format="json", HTTP_AV_API_KEY="0" * 16 + ":wrong",
    )

    assert view(request).status_code == 401


# ---------------------------------------------------------------- GET

def test_get_lists_only_own_checks(requester, target, stranger):
    own = CheckEvent.objects.create(requester=requester, target=target, request=GET_REQUEST)
    CheckEvent.objects.create(requester=stranger, target=target, request=GET_REQUEST)
    # the caller is only the target of this one, it is not their request
    CheckEvent.objects.create(requester=target, target=requester, request=GET_REQUEST)

    response = get(requester)

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["request"] == own.request


def test_get_returns_newest_first(requester, target):
    now = timezone.now()
    # created in a mixed order on purpose; the request text tells them apart
    for age in (3, 1, 2):
        event = CheckEvent.objects.create(
            requester=requester, target=target, request=f"GET /age{age} HTTP/1.1\nHost: h\n\n"
        )
        CheckEvent.objects.filter(pk=event.pk).update(timestamp=now - timedelta(days=age))

    response = get(requester)

    assert [item["request"].split()[1] for item in response.data] == ["/age1", "/age2", "/age3"]


def test_get_without_history_is_empty(requester):
    response = get(requester)

    assert response.status_code == 200
    assert response.data == []


def test_get_does_not_expose_the_requester(requester, target):
    CheckEvent.objects.create(requester=requester, target=target, request=GET_REQUEST)

    item = get(requester).data[0]

    assert set(item) == {"target", "verdict", "reason", "snapshot", "request"}


# ---------------------------------------------------------------- history is append-only

@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_history_can_not_be_changed_through_the_view(requester, method):
    request = getattr(factory, method)("/checks")
    force_authenticate(request, user=requester)

    assert view(request).status_code == 405
