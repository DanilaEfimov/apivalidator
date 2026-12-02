"""
tests for RuleSerializer: input validation, read-only fields, duplicate names,
saving and output shape
"""

from types import SimpleNamespace

import pytest

from apivalidator.dsl.limits import LIMITS
from apivalidator.rules.models import Rule
from apivalidator.rules.serializers import RuleSerializer

VALID_SOURCE = 'r := p: method in ["GET"]'
OTHER_VALID_SOURCE = 'r := p: method in ["POST"]'

pytestmark = pytest.mark.django_db  # every test here may touch the database


def payload(**overrides) -> dict:
    """a valid request body; pass keyword arguments to break or change a field"""
    data = {"name": "limit", "source": VALID_SOURCE}
    data.update(overrides)
    return data


def make_serializer(user, *args, **kwargs) -> RuleSerializer:
    """
    builds the serializer the way a view does: with context["request"].
    validate() reads the current peer from request.user, so the context is required.
    SimpleNamespace is enough: the serializer needs nothing but the `user` attribute
    """
    kwargs.setdefault("context", {"request": SimpleNamespace(user=user)})
    return RuleSerializer(*args, **kwargs)


# ---------------------------------------------------------------- input validation

def test_valid_payload_is_accepted(peer):
    serializer = make_serializer(peer, data=payload())

    assert serializer.is_valid(), serializer.errors


@pytest.mark.parametrize("missing", ["name", "source"])
def test_required_fields(peer, missing):
    data = payload()
    del data[missing]

    serializer = make_serializer(peer, data=data)

    assert not serializer.is_valid()
    assert missing in serializer.errors


@pytest.mark.parametrize("name", ["1abc", "a-b", "a b", "a" * 65, ""])
def test_bad_name_is_rejected(peer, name):
    serializer = make_serializer(peer, data=payload(name=name))

    assert not serializer.is_valid()
    assert "name" in serializer.errors


def test_syntax_error_in_source_is_rejected(peer):
    serializer = make_serializer(peer, data=payload(source="r := p: method =="))

    assert not serializer.is_valid()
    assert "source" in serializer.errors


def test_syntax_error_message_contains_position(peer):
    serializer = make_serializer(peer, data=payload(source="r := p: method == @"))

    assert not serializer.is_valid()
    message = str(serializer.errors["source"][0])
    # the position is part of the text: drf would turn separate fields into strings
    assert "line 1" in message
    assert "column 19" in message


def test_too_long_source_is_rejected(peer):
    serializer = make_serializer(peer, data=payload(source="x" * (LIMITS.max_rule_len + 1)))

    assert not serializer.is_valid()
    assert "source" in serializer.errors


def test_all_errors_are_reported_together(peer):
    # drf collects errors of all fields instead of stopping at the first one
    serializer = make_serializer(peer, data=payload(name="1abc", source="@@@"))

    assert not serializer.is_valid()
    assert {"name", "source"} <= set(serializer.errors)


# ---------------------------------------------------------------- fields the client must not control

def test_creator_from_body_is_ignored(peer, other_peer):
    serializer = make_serializer(peer, data=payload(creator=other_peer.pk))

    assert serializer.is_valid(), serializer.errors
    assert "creator" not in serializer.validated_data


def test_creator_from_body_does_not_change_the_owner(peer, other_peer):
    serializer = make_serializer(peer, data=payload(creator=other_peer.pk))
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    assert rule.creator == peer


@pytest.mark.parametrize("field", ["created_at", "updated_at"])
def test_read_only_fields_are_ignored(peer, field):
    serializer = make_serializer(peer, data=payload(**{field: "2000-01-01T00:00:00Z"}))

    assert serializer.is_valid(), serializer.errors
    assert field not in serializer.validated_data


# ---------------------------------------------------------------- duplicate names

def test_duplicate_name_is_rejected_with_400_not_500(peer, make_rule):
    make_rule(name="Limit")  # the stored name differs from the new one only by case
    serializer = make_serializer(peer, data=payload(name="limit"))

    assert not serializer.is_valid()
    assert "name" in serializer.errors


def test_exact_duplicate_name_is_rejected(peer, make_rule):
    make_rule(name="limit")
    serializer = make_serializer(peer, data=payload(name="limit"))

    assert not serializer.is_valid()
    assert "name" in serializer.errors


def test_duplicate_name_message_is_readable(peer, make_rule):
    make_rule(name="limit")
    serializer = make_serializer(peer, data=payload(name="LIMIT"))

    assert not serializer.is_valid()
    assert "already exists" in str(serializer.errors["name"][0])


def test_duplicate_check_does_not_create_anything(peer, make_rule):
    make_rule(name="limit")
    serializer = make_serializer(peer, data=payload(name="limit"))

    assert not serializer.is_valid()
    assert Rule.objects.count() == 1


def test_same_name_for_another_owner_is_valid(other_peer, make_rule):
    make_rule(name="limit")  # belongs to `peer`
    serializer = make_serializer(other_peer, data=payload(name="limit"))

    assert serializer.is_valid(), serializer.errors


def test_updating_a_rule_with_its_own_name_is_valid(peer, make_rule):
    # validate() must exclude the rule being edited (self.instance)
    rule = make_rule(name="limit")
    serializer = make_serializer(peer, rule, data={"name": "limit", "source": OTHER_VALID_SOURCE})

    assert serializer.is_valid(), serializer.errors


def test_changing_only_the_case_of_own_name_is_valid(peer, make_rule):
    rule = make_rule(name="Limit")
    serializer = make_serializer(peer, rule, data={"name": "limit", "source": VALID_SOURCE})

    assert serializer.is_valid(), serializer.errors


def test_renaming_to_a_name_of_another_rule_is_rejected(peer, make_rule):
    make_rule(name="first")
    second = make_rule(name="second")
    serializer = make_serializer(peer, second, data={"name": "FIRST", "source": VALID_SOURCE})

    assert not serializer.is_valid()
    assert "name" in serializer.errors


def test_partial_update_without_name_skips_the_duplicate_check(peer, make_rule):
    # PATCH with only the source: there is no name in the data, so there is nothing to check
    rule = make_rule(name="limit")
    serializer = make_serializer(peer, rule, data={"source": OTHER_VALID_SOURCE}, partial=True)

    assert serializer.is_valid(), serializer.errors


# ---------------------------------------------------------------- saving

def test_save_creates_a_rule_for_the_given_creator(peer):
    serializer = make_serializer(peer, data=payload())
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    rule.refresh_from_db()
    assert rule.name == "limit"
    assert rule.source == VALID_SOURCE
    assert rule.creator == peer


def test_rule_is_active_when_is_active_is_omitted(peer):
    serializer = make_serializer(peer, data=payload())
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    rule.refresh_from_db()
    assert rule.is_active is True


def test_is_active_can_be_set_to_false(peer):
    serializer = make_serializer(peer, data=payload(is_active=False))
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    rule.refresh_from_db()
    assert rule.is_active is False


def test_invalid_data_creates_nothing(peer):
    serializer = make_serializer(peer, data=payload(source="@@@"))

    assert not serializer.is_valid()
    assert Rule.objects.count() == 0


# ---------------------------------------------------------------- updating

def test_partial_update_changes_source(peer, make_rule):
    rule = make_rule(source=VALID_SOURCE)
    serializer = make_serializer(peer, rule, data={"source": OTHER_VALID_SOURCE}, partial=True)
    assert serializer.is_valid(), serializer.errors

    serializer.save()

    rule.refresh_from_db()
    assert rule.source == OTHER_VALID_SOURCE
    assert rule.name == "limit"  # the rest is untouched


def test_partial_update_with_bad_source_is_rejected(peer, make_rule):
    rule = make_rule(source=VALID_SOURCE)
    serializer = make_serializer(peer, rule, data={"source": "@@@"}, partial=True)

    assert not serializer.is_valid()
    assert "source" in serializer.errors
    rule.refresh_from_db()
    assert rule.source == VALID_SOURCE


# ---------------------------------------------------------------- output
# output does not run validate(), so no context is needed here

def test_output_has_exactly_the_public_fields(make_rule):
    data = RuleSerializer(make_rule()).data

    assert set(data) == {"name", "source", "is_active", "created_at", "updated_at"}


def test_output_never_exposes_creator(make_rule):
    assert "creator" not in RuleSerializer(make_rule()).data


def test_output_for_a_list(make_rule):
    make_rule(name="first")
    make_rule(name="second")

    data = RuleSerializer(Rule.objects.order_by("name"), many=True).data

    assert [item["name"] for item in data] == ["first", "second"]
