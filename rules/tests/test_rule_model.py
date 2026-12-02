"""
tests for rules.models: the name validator, defaults, constraints and the Rule methods
"""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apivalidator.dsl.limits import LIMITS
from apivalidator.rules.models import Rule, validate_rule_name

VALID_SOURCE = 'r := p: method in ["GET"]'
OTHER_VALID_SOURCE = 'r := p: method in ["POST"]'


def backdate_updated_at(rule: Rule) -> None:
    """
    moves updated_at one day back directly in the db.
    QuerySet.update() does not trigger auto_now, so the value stays as we set it.
    this makes "updated_at changed" checks deterministic (no sleeping, no flaky clock)
    """
    old = timezone.now() - timedelta(days=1)
    Rule.objects.filter(pk=rule.pk).update(updated_at=old)
    rule.refresh_from_db()


# ---------------------------------------------------------------- name validator (no db)

@pytest.mark.parametrize("name", [
    "a",
    "A",
    "_",
    "_private",
    "limit",
    "Rule_1",
    "a" * 64,  # the longest allowed name
])
def test_valid_names_pass_validator(name):
    validate_rule_name(name)  # must not raise


@pytest.mark.parametrize("name", [
    "",
    "1abc",       # starts with a digit
    "a-b",        # '-' is not allowed
    "a.b",        # '.' is not allowed (unlike peer names)
    "a b",        # space
    " abc",       # leading space
    "abc\n",      # trailing newline: this is why the regex ends with \Z, not $
    "правило",    # non-ascii letters
    "a" * 65,     # one char too long
])
def test_invalid_names_fail_validator(name):
    with pytest.raises(ValidationError) as exc:
        validate_rule_name(name)
    assert exc.value.code == "invalid_rule_name"


# ---------------------------------------------------------------- field definitions

def test_source_max_length_comes_from_limits():
    # a guard against the model and dsl/limits.py drifting apart
    assert Rule._meta.get_field("source").max_length == LIMITS.max_rule_len


def test_name_max_length_matches_validator():
    # the validator allows up to 64 chars, so the column must hold 64 too
    assert Rule._meta.get_field("name").max_length == 64


# ---------------------------------------------------------------- creation and defaults

@pytest.mark.django_db
def test_new_rule_is_active_by_default(make_rule):
    rule = make_rule()
    rule.refresh_from_db()

    assert rule.is_active is True


@pytest.mark.django_db
def test_timestamps_are_set_on_creation(make_rule):
    rule = make_rule()

    assert rule.created_at is not None
    assert rule.updated_at is not None


@pytest.mark.django_db
def test_str_returns_source(make_rule):
    assert str(make_rule(source=VALID_SOURCE)) == VALID_SOURCE


# ---------------------------------------------------------------- uniqueness

@pytest.mark.django_db
def test_same_name_for_same_owner_is_rejected(make_rule):
    make_rule(name="limit")

    # atomic() keeps the test transaction usable after the database error
    with pytest.raises(IntegrityError), transaction.atomic():
        make_rule(name="limit")


@pytest.mark.django_db
def test_name_uniqueness_ignores_case(make_rule):
    make_rule(name="Limit")

    with pytest.raises(IntegrityError), transaction.atomic():
        make_rule(name="limit")


@pytest.mark.django_db
def test_same_name_for_different_owners_is_allowed(make_rule, other_peer):
    make_rule(name="limit")
    other = make_rule(name="limit", creator=other_peer)

    assert other.pk is not None


@pytest.mark.django_db
def test_different_names_for_same_owner_are_allowed(make_rule):
    make_rule(name="first")
    second = make_rule(name="second")

    assert second.pk is not None


@pytest.mark.django_db
def test_full_clean_reports_duplicate_name(peer, make_rule):
    # needs django 4.1+: full_clean() also checks Meta.constraints
    make_rule(name="Limit")
    duplicate = Rule(name="limit", creator=peer, source=VALID_SOURCE)

    with pytest.raises(ValidationError):
        duplicate.full_clean()


# ---------------------------------------------------------------- full_clean on fields

@pytest.mark.django_db
def test_full_clean_accepts_valid_rule(peer):
    Rule(name="limit", creator=peer, source=VALID_SOURCE).full_clean()  # must not raise


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["1abc", "a-b", "a" * 65])
def test_full_clean_rejects_bad_name(peer, name):
    with pytest.raises(ValidationError) as exc:
        Rule(name=name, creator=peer, source=VALID_SOURCE).full_clean()
    assert "name" in exc.value.message_dict


@pytest.mark.django_db
def test_full_clean_rejects_too_long_source(peer):
    too_long = "x" * (LIMITS.max_rule_len + 1)

    with pytest.raises(ValidationError) as exc:
        Rule(name="limit", creator=peer, source=too_long).full_clean()
    assert "source" in exc.value.message_dict


@pytest.mark.django_db
def test_full_clean_accepts_source_of_max_length(peer):
    at_limit = "x" * LIMITS.max_rule_len

    # the model checks only the length; whether the text is a valid rule is the serializer's job
    Rule(name="limit", creator=peer, source=at_limit).full_clean()


# ---------------------------------------------------------------- relations

@pytest.mark.django_db
def test_related_name_gives_access_to_peer_rules(peer, other_peer, make_rule):
    mine = make_rule(name="mine")
    make_rule(name="theirs", creator=other_peer)

    assert list(peer.rules.all()) == [mine]


@pytest.mark.django_db
def test_deleting_peer_deletes_its_rules(peer, other_peer, make_rule):
    make_rule(name="mine")
    kept = make_rule(name="theirs", creator=other_peer)

    peer.delete()

    assert list(Rule.objects.all()) == [kept]


# ---------------------------------------------------------------- activate / deactivate

@pytest.mark.django_db
def test_deactivate_turns_rule_off_and_persists(make_rule):
    rule = make_rule()

    rule.deactivate()

    rule.refresh_from_db()  # re-read from the db: the change must really be saved
    assert rule.is_active is False


@pytest.mark.django_db
def test_activate_turns_rule_on_and_persists(make_rule):
    rule = make_rule(is_active=False)

    rule.activate()

    rule.refresh_from_db()
    assert rule.is_active is True


@pytest.mark.django_db
def test_deactivate_twice_is_harmless(make_rule):
    rule = make_rule()

    rule.deactivate()
    rule.deactivate()

    rule.refresh_from_db()
    assert rule.is_active is False


@pytest.mark.django_db
def test_activate_twice_is_harmless(make_rule):
    rule = make_rule(is_active=False)

    rule.activate()
    rule.activate()

    rule.refresh_from_db()
    assert rule.is_active is True


@pytest.mark.django_db
def test_deactivate_touches_only_this_rule(make_rule):
    target = make_rule(name="target")
    other = make_rule(name="other")

    target.deactivate()

    other.refresh_from_db()
    assert other.is_active is True


@pytest.mark.django_db
def test_deactivate_refreshes_updated_at(make_rule):
    rule = make_rule()
    backdate_updated_at(rule)
    before = rule.updated_at

    rule.deactivate()

    rule.refresh_from_db()
    assert rule.updated_at > before


@pytest.mark.django_db
def test_activate_refreshes_updated_at(make_rule):
    rule = make_rule(is_active=False)
    backdate_updated_at(rule)
    before = rule.updated_at

    rule.activate()

    rule.refresh_from_db()
    assert rule.updated_at > before


# ---------------------------------------------------------------- set_source

@pytest.mark.django_db
def test_set_source_replaces_source_and_persists(make_rule):
    rule = make_rule(source=VALID_SOURCE)

    rule.set_source(OTHER_VALID_SOURCE)

    rule.refresh_from_db()
    assert rule.source == OTHER_VALID_SOURCE


@pytest.mark.django_db
def test_set_source_refreshes_updated_at_but_not_created_at(make_rule):
    rule = make_rule()
    backdate_updated_at(rule)
    created_before = rule.created_at
    updated_before = rule.updated_at

    rule.set_source(OTHER_VALID_SOURCE)

    rule.refresh_from_db()
    assert rule.updated_at > updated_before
    assert rule.created_at == created_before


@pytest.mark.django_db
def test_set_source_does_not_change_other_fields(make_rule):
    rule = make_rule(name="keep", is_active=False)

    rule.set_source(OTHER_VALID_SOURCE)

    rule.refresh_from_db()
    assert rule.name == "keep"
    assert rule.is_active is False


@pytest.mark.django_db
def test_set_source_touches_only_this_rule(make_rule):
    target = make_rule(name="target")
    other = make_rule(name="other", source=VALID_SOURCE)

    target.set_source(OTHER_VALID_SOURCE)

    other.refresh_from_db()
    assert other.source == VALID_SOURCE


# ---------------------------------------------------------------- plain save

@pytest.mark.django_db
def test_plain_save_also_refreshes_updated_at(make_rule):
    # auto_now fires on any save() that includes the field (a plain save() includes all fields)
    rule = make_rule()
    backdate_updated_at(rule)
    before = rule.updated_at

    rule.save()

    rule.refresh_from_db()
    assert rule.updated_at > before