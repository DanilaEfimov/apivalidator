"""
tests for Checker.check: a parsed request against the active rules of a peer
"""
import pytest

from apivalidator.checks.services import Checker, CheckResponse
from apivalidator.dsl.evaluator import Request

from .conftest import RULE_GET_ONLY, RULE_POST_ONLY

pytestmark = pytest.mark.django_db


def get_request(**overrides) -> Request:
    params = dict(method="GET", path="/api/users")
    params.update(overrides)
    return Request(**params)


def test_target_without_rules_is_satisfied(target):
    result = Checker.check(target, get_request())

    assert isinstance(result, CheckResponse)
    assert result.verdict.satisfied is True
    assert result.verdict.what == ["target has no active rules"]
    assert result.snapshot == []


def test_inactive_rule_is_ignored(target, make_rule):
    make_rule(target, RULE_POST_ONLY, is_active=False)

    result = Checker.check(target, get_request())

    assert result.verdict.satisfied is True
    assert result.snapshot == []


def test_rules_of_other_peers_are_ignored(target, stranger, make_rule):
    make_rule(stranger, RULE_POST_ONLY)

    result = Checker.check(target, get_request())

    assert result.verdict.satisfied is True
    assert result.snapshot == []


def test_satisfied_rule(target, make_rule):
    make_rule(target, RULE_GET_ONLY)

    result = Checker.check(target, get_request())

    assert result.verdict.satisfied is True
    assert result.verdict.what == ["all rules are satisfied"]
    assert result.snapshot == [RULE_GET_ONLY]


def test_violated_rule(target, make_rule):
    make_rule(target, RULE_POST_ONLY)

    result = Checker.check(target, get_request())

    assert result.verdict.satisfied is False
    assert result.snapshot == [RULE_POST_ONLY]


def test_one_violated_rule_among_satisfied_ones_fails_the_check(target, make_rule):
    make_rule(target, RULE_GET_ONLY)
    make_rule(target, RULE_POST_ONLY)

    result = Checker.check(target, get_request())

    assert result.verdict.satisfied is False


def test_all_satisfied_rules_pass_and_all_are_in_the_snapshot(target, make_rule):
    second = 'path_api := p: path starts_with "/api"'
    make_rule(target, RULE_GET_ONLY)
    make_rule(target, second)

    result = Checker.check(target, get_request())

    assert result.verdict.satisfied is True
    assert sorted(result.snapshot) == sorted([RULE_GET_ONLY, second])


def test_the_same_rule_gives_different_verdicts_for_different_requests(target, make_rule):
    make_rule(target, RULE_GET_ONLY)

    assert Checker.check(target, get_request(method="GET")).verdict.satisfied is True
    assert Checker.check(target, get_request(method="POST")).verdict.satisfied is False


def test_rule_that_looks_into_the_body(target, make_rule):
    make_rule(target, 'has_name := p: body.name == "bob"')

    ok = Checker.check(target, get_request(method="POST", body={"name": "bob"}))
    bad = Checker.check(target, get_request(method="POST", body={"name": "eve"}))
    absent = Checker.check(target, get_request(method="POST"))

    assert ok.verdict.satisfied is True
    assert bad.verdict.satisfied is False
    assert absent.verdict.satisfied is False
