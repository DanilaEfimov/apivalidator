"""
tests for RuleSerializer: input validation, read-only fields, saving and output shape
"""

from types import SimpleNamespace

import pytest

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


# ---------------------------------------------------------------- input validation

def test_valid_payload_is_accepted():
    serializer = RuleSerializer(data=payload())

    assert serializer.is_valid(), serializer.errors


@pytest.mark.parametrize("missing", ["name", "source"])
def test_required_fields(missing):
    data = payload()
    del data[missing]

    serializer = RuleSerializer(data=data)

    assert not serializer.is_valid()
    assert missing in serializer.errors


@pytest.mark.parametrize("name", ["1abc", "a-b", "a b", "a" * 65, ""])
def test_bad_name_is_rejected(name):
    serializer = RuleSerializer(data=payload(name=name))

    assert not serializer.is_valid()
    assert "name" in serializer.errors


def test_syntax_error_in_source_is_rejected():
    serializer = RuleSerializer(data=payload(source="r := p: method =="))

    assert not serializer.is_valid()
    assert "source" in serializer.errors


def test_syntax_error_message_contains_position():
    serializer = RuleSerializer(data=payload(source="r := p: method == @"))

    assert not serializer.is_valid()
    message = str(serializer.errors["source"][0])
    # the position is part of the text: drf would turn separate fields into strings
    assert "line 1" in message
    assert "column 19" in message


def test_too_long_source_is_rejected():
    from apivalidator.dsl.limits import LIMITS

    serializer = RuleSerializer(data=payload(source="x" * (LIMITS.max_rule_len + 1)))

    assert not serializer.is_valid()
    assert "source" in serializer.errors


def test_all_errors_are_reported_together():
    # drf collects errors of all fields instead of stopping at the first one
    serializer = RuleSerializer(data=payload(name="1abc", source="@@@"))

    assert not serializer.is_valid()
    assert {"name", "source"} <= set(serializer.errors)


# ---------------------------------------------------------------- fields the client must not control

def test_creator_from_body_is_ignored(other_peer):
    serializer = RuleSerializer(data=payload(creator=other_peer.pk))

    assert serializer.is_valid(), serializer.errors
    assert "creator" not in serializer.validated_data


def test_creator_from_body_does_not_change_the_owner(peer, other_peer):
    serializer = RuleSerializer(data=payload(creator=other_peer.pk))
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    assert rule.creator == peer


@pytest.mark.parametrize("field", ["created_at", "updated_at"])
def test_read_only_fields_are_ignored(field):
    serializer = RuleSerializer(data=payload(**{field: "2000-01-01T00:00:00Z"}))

    assert serializer.is_valid(), serializer.errors
    assert field not in serializer.validated_data


# ---------------------------------------------------------------- saving

def test_save_creates_a_rule_for_the_given_creator(peer):
    serializer = RuleSerializer(data=payload())
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    rule.refresh_from_db()
    assert rule.name == "limit"
    assert rule.source == VALID_SOURCE
    assert rule.creator == peer


def test_rule_is_active_when_is_active_is_omitted(peer):
    serializer = RuleSerializer(data=payload())
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    rule.refresh_from_db()
    assert rule.is_active is True


def test_is_active_can_be_set_to_false(peer):
    serializer = RuleSerializer(data=payload(is_active=False))
    assert serializer.is_valid(), serializer.errors

    rule = serializer.save(creator=peer)

    rule.refresh_from_db()
    assert rule.is_active is False


def test_invalid_data_creates_nothing(peer):
    serializer = RuleSerializer(data=payload(source="@@@"))

    assert not serializer.is_valid()
    assert Rule.objects.count() == 0


# ---------------------------------------------------------------- updating

def test_partial_update_changes_source(make_rule):
    rule = make_rule(source=VALID_SOURCE)
    serializer = RuleSerializer(rule, data={"source": OTHER_VALID_SOURCE}, partial=True)
    assert serializer.is_valid(), serializer.errors

    serializer.save()

    rule.refresh_from_db()
    assert rule.source == OTHER_VALID_SOURCE
    assert rule.name == "limit"  # the rest is untouched


def test_partial_update_with_bad_source_is_rejected(make_rule):
    rule = make_rule(source=VALID_SOURCE)
    serializer = RuleSerializer(rule, data={"source": "@@@"}, partial=True)

    assert not serializer.is_valid()
    assert "source" in serializer.errors
    rule.refresh_from_db()
    assert rule.source == VALID_SOURCE


# ---------------------------------------------------------------- output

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


# ---------------------------------------------------------------- duplicate names (validate() is not written yet)

def request_of(peer):
    """a minimal stand-in for the drf request: validate() will read context["request"].user"""
    return SimpleNamespace(user=peer)


@pytest.mark.xfail(
    strict=True,
    reason="validate() with the duplicate-name check is not implemented yet; "
           "strict=True: when it starts to pass, remove this marker",
)
def test_duplicate_name_is_rejected_with_400_not_500(peer, make_rule):
    make_rule(name="Limit")
    serializer = RuleSerializer(data=payload(name="limit"), context={"request": request_of(peer)})

    assert not serializer.is_valid()
    assert "name" in serializer.errors


def test_same_name_for_another_owner_is_valid(other_peer, make_rule):
    make_rule(name="limit")  # belongs to `peer`
    serializer = RuleSerializer(data=payload(name="limit"), context={"request": request_of(other_peer)})

    assert serializer.is_valid(), serializer.errors


def test_updating_a_rule_with_its_own_name_is_valid(peer, make_rule):
    # when validate() appears, it must exclude the rule being edited (self.instance)
    rule = make_rule(name="limit")
    serializer = RuleSerializer(
        rule,
        data={"name": "limit", "source": OTHER_VALID_SOURCE},
        context={"request": request_of(peer)},
    )

    assert serializer.is_valid(), serializer.errors
