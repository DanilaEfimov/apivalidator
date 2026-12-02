"""
tests for SourceChecker and Verdict: length limit first, then syntax.
no database is needed here
"""

import pytest

from apivalidator.dsl.limits import LIMITS

# adjust the module path if SourceChecker lives in another file
from apivalidator.rules import checker as rules_checker
from apivalidator.rules.checker import SourceChecker, Verdict

VALID_SOURCES = [
    'r := p: method in ["GET"]',
    'r := p: method == "GET" and len(body.items) > 0',  # example from the parse() docstring
]


# ---------------------------------------------------------------- Verdict

def test_verdict_defaults_describe_a_failure_without_details():
    verdict = Verdict()

    assert verdict.is_valid is False
    assert verdict.what == ""
    assert verdict.line is None
    assert verdict.column is None
    assert verdict.rule is None


# ---------------------------------------------------------------- valid input

@pytest.mark.parametrize("source", VALID_SOURCES)
def test_valid_rule_is_accepted(source):
    verdict = SourceChecker.check(source)

    assert verdict.is_valid, verdict.what
    assert verdict.rule is not None


def test_valid_verdict_has_no_error_details():
    verdict = SourceChecker.check(VALID_SOURCES[0])

    assert verdict.what == ""
    assert verdict.line is None
    assert verdict.column is None


def test_source_of_exactly_max_length_is_accepted():
    # build a valid rule whose length equals the limit: pad a string literal
    head, tail = 'r := p: method in ["', '"]'
    padding = LIMITS.max_rule_len - len(head) - len(tail)
    assert padding >= 0, "max_rule_len is too small for this test"
    source = head + "a" * padding + tail
    assert len(source) == LIMITS.max_rule_len

    verdict = SourceChecker.check(source)

    assert verdict.is_valid, verdict.what


# ---------------------------------------------------------------- length limit

def test_too_long_source_is_rejected():
    source = "x" * (LIMITS.max_rule_len + 1)

    verdict = SourceChecker.check(source)

    assert not verdict.is_valid
    assert verdict.rule is None
    assert verdict.line is None  # this is not a syntax error, so there is no position
    assert "too long" in verdict.what


def test_too_long_source_never_reaches_the_parser(monkeypatch):
    def boom(text):
        raise AssertionError("parse() must not be called for an oversized source")

    monkeypatch.setattr(rules_checker, "parse", boom)

    verdict = SourceChecker.check("x" * (LIMITS.max_rule_len + 1))

    assert not verdict.is_valid


# ---------------------------------------------------------------- syntax errors

@pytest.mark.parametrize("source", [
    "",  # empty text
    "r :=",  # the predicate is missing
    "r := p: method ==",  # the right operand is missing
    'r := p: method == "GET" and',  # dangling operator
    'r := p: method in [',  # unclosed list
    'r := p: method == "GET',  # unclosed string
    "@@@",  # garbage
    "r := p method",  # no colon after the predicate name
])
def test_syntax_error_is_reported_not_raised(source):
    verdict = SourceChecker.check(source)

    assert not verdict.is_valid
    assert verdict.rule is None
    assert verdict.what != ""


def test_unexpected_character_reports_position():
    #           123456789012345678 9
    source = "r := p: method == @"

    verdict = SourceChecker.check(source)

    assert not verdict.is_valid
    assert verdict.line == 1
    assert verdict.column == 19  # position of '@'


# ---------------------------------------------------------------- not a rule of this language

@pytest.mark.parametrize("source", [
    "r := p: nosuchfield == 1",  # unknown field
    "r := p: nosuchfunc(1) == 1",  # unknown function
    "правило := p: method == 1",  # non-ascii identifier
])
def test_unknown_constructs_are_rejected(source):
    verdict = SourceChecker.check(source)

    assert not verdict.is_valid
    assert verdict.what != ""


def test_bad_escape_in_string_does_not_crash():
    # \x without hex digits: ast.literal_eval raises SyntaxError inside the transformer,
    # lark wraps it into VisitError. it must become a normal verdict, not a 500
    verdict = SourceChecker.check(r'r := p: method == "\x"')

    assert isinstance(verdict, Verdict)
    assert not verdict.is_valid


# ---------------------------------------------------------------- stress

def test_deep_nesting_does_not_crash():
    # as deep as the length limit allows: this is what could exhaust the python stack
    prefix, suffix = "r := p: ", "method"
    depth = max((LIMITS.max_rule_len - len(prefix) - len(suffix)) // len("not "), 1)
    source = prefix + "not " * depth + suffix
    assert len(source) <= LIMITS.max_rule_len

    verdict = SourceChecker.check(source)  # the main point: no exception

    assert isinstance(verdict, Verdict)
    assert verdict.is_valid or verdict.what != ""


def test_many_predicates_do_not_crash():
    prefix = "r := "
    one = 'p: method == "GET"'
    count = max((LIMITS.max_rule_len - len(prefix)) // (len(one) + 2), 1)
    source = prefix + ", ".join([one] * count)
    assert len(source) <= LIMITS.max_rule_len

    verdict = SourceChecker.check(source)

    assert isinstance(verdict, Verdict)
