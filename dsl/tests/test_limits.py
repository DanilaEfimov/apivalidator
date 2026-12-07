"""
tests for apivalidator.dsl.limits and for how the evaluator uses it.

run from the project root:  python -m pytest tests/test_limits.py -v

tests marked xfail(strict=True) describe known defects: they turn red (XPASS)
as soon as the defect is fixed, which is the reminder to delete the marker.
"""
import dataclasses
import threading
import time

import pytest

from apivalidator.dsl import evaluator as evaluator_mod
from apivalidator.dsl.evaluator import Evaluator, Request, DslComparisonError
from apivalidator.dsl.limits import (
    LIMITS, REGEX_TIMEOUT, Limits, LimitError, Budget, with_limits, limit_scope, _BUDGET,
)
from apivalidator.dsl.parser import parse


# ---------------------------------------
# helpers
# ---------------------------------------

def L(**overrides) -> Limits:
    """default limits with only the given fields replaced"""
    return dataclasses.replace(LIMITS, **overrides)


@with_limits
def _recurse(n: int) -> int:
    """a guarded function that uses n + 1 levels of depth"""
    return _recurse(n - 1) if n else 0


@with_limits
def _boom():
    raise ValueError("boom")


def evaluate(text: str, req: Request | None = None):
    return Evaluator().evaluate(parse(text), req or Request("GET", "/"))


# ---------------------------------------
# Limits and the default set
# ---------------------------------------

class TestLimitsModel:
    def test_limits_are_frozen(self):
        with pytest.raises(dataclasses.FrozenInstanceError):
            LIMITS.max_recurse_depth = 100

    def test_defaults_are_sane(self):
        assert LIMITS.max_recurse_depth > 0
        assert LIMITS.max_rule_len > 0
        assert LIMITS.max_rule_len < LIMITS.max_request_len
        assert LIMITS.request_timeout > 0

    def test_request_timeout_covers_the_regex_step(self):
        # both are in milliseconds: the whole evaluation must be allowed
        # to last longer than a single regex
        assert LIMITS.request_timeout > REGEX_TIMEOUT

    def test_replace_gives_a_new_object(self):
        small = L(max_recurse_depth=1)
        assert small.max_recurse_depth == 1
        assert LIMITS.max_recurse_depth != 1


class TestLimitError:
    def test_is_a_runtime_error_not_a_value_error(self):
        # must not be swallowed by code that catches DSL errors (ValueError)
        assert issubclass(LimitError, RuntimeError)
        assert not issubclass(LimitError, ValueError)

    def test_carries_message_and_limits(self):
        e = LimitError("max recurse depth reached", LIMITS)
        assert e.message == "max recurse depth reached"
        assert e.limits is LIMITS
        assert "max recurse depth reached" in str(e)


# ---------------------------------------
# with_limits / limit_scope
# ---------------------------------------

class TestWithLimits:
    def test_outside_a_scope_nothing_is_limited(self):
        assert _BUDGET.get() is None
        assert _recurse(LIMITS.max_recurse_depth * 10) == 0

    def test_wrapper_keeps_the_function_metadata(self):
        assert _recurse.__name__ == "_recurse"

    def test_depth_exactly_at_the_limit_is_allowed(self):
        with limit_scope(L(max_recurse_depth=3)):
            assert _recurse(2) == 0          # 3 levels

    def test_one_level_over_the_limit_raises(self):
        with limit_scope(L(max_recurse_depth=3)):
            with pytest.raises(LimitError) as info:
                _recurse(3)                   # 4 levels
        assert "depth" in info.value.message
        assert info.value.limits.max_recurse_depth == 3

    def test_sequential_calls_do_not_accumulate_depth(self):
        with limit_scope(L(max_recurse_depth=3)):
            for _ in range(100):
                _recurse(2)

    def test_depth_is_restored_when_the_function_raises(self):
        with limit_scope(L(max_recurse_depth=3)):
            budget = _BUDGET.get()
            for _ in range(10):
                with pytest.raises(ValueError):
                    _boom()
            assert budget.depth == 0

    @pytest.mark.xfail(strict=True, reason=(
        "Budget.enter() increments the depth before raising, and with_limits() calls it "
        "outside the try block, so leave() is never called for the level that failed: "
        "after a caught LimitError the depth stays 1 too high. "
        "Fix: decrement in enter() before raising, or move enter() into the try"))
    def test_depth_is_restored_after_a_caught_limit_error(self):
        with limit_scope(L(max_recurse_depth=3)):
            budget = _BUDGET.get()
            with pytest.raises(LimitError):
                _recurse(3)
            assert budget.depth == 0


class TestScope:
    def test_scope_installs_and_removes_the_budget(self):
        assert _BUDGET.get() is None
        with limit_scope():
            budget = _BUDGET.get()
            assert isinstance(budget, Budget)
            assert budget.limits is LIMITS
        assert _BUDGET.get() is None

    def test_scope_is_closed_when_the_block_raises(self):
        with pytest.raises(RuntimeError):
            with limit_scope():
                raise RuntimeError("inside")
        assert _BUDGET.get() is None

    def test_every_scope_gets_a_fresh_budget(self):
        with limit_scope(L(max_recurse_depth=3)):
            first = _BUDGET.get()
            _recurse(2)
        with limit_scope(L(max_recurse_depth=3)):
            second = _BUDGET.get()
            assert second is not first
            assert second.depth == 0

    def test_nested_scopes_use_their_own_limits_and_restore_the_outer_one(self):
        with limit_scope(L(max_recurse_depth=10)):
            outer = _BUDGET.get()
            with limit_scope(L(max_recurse_depth=2)):
                with pytest.raises(LimitError):
                    _recurse(2)               # 3 levels > 2
            assert _BUDGET.get() is outer
            assert _recurse(5) == 0           # the outer limit (10) applies again

    def test_threads_have_independent_budgets(self):
        n = 4
        barrier = threading.Barrier(n)
        depths, errors = [], []

        def worker():
            try:
                with limit_scope(L(max_recurse_depth=3)):
                    barrier.wait(timeout=5)   # all scopes are open at the same time
                    _recurse(2)
                    depths.append(_BUDGET.get().depth)
            except Exception as e:            # an exception in a thread would be lost otherwise
                errors.append(e)

        threads = [threading.Thread(target=worker) for _ in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)
        assert errors == []
        assert depths == [0] * n

    def test_a_scope_is_not_visible_from_another_thread(self):
        seen = []
        with limit_scope():
            t = threading.Thread(target=lambda: seen.append(_BUDGET.get()))
            t.start()
            t.join(timeout=5)
        assert seen == [None]


class TestDeadline:
    def test_deadline_is_fixed_at_scope_entry(self):
        before = time.monotonic()
        budget = Budget(L(request_timeout=2000))
        after = time.monotonic()
        assert before + 2.0 <= budget.deadline <= after + 2.0

    def test_passing_the_deadline_raises(self):
        with limit_scope(L()):
            _BUDGET.get().deadline = time.monotonic() - 1     # deterministic, no sleeping
            with pytest.raises(LimitError) as info:
                _recurse(0)
        assert "timeout" in info.value.message

    def test_deadline_covers_the_whole_scope_not_one_call(self):
        with limit_scope(L()):
            _recurse(0)                                        # fine
            _BUDGET.get().deadline = time.monotonic() - 1      # time ran out between calls
            with pytest.raises(LimitError):
                _recurse(0)

    def test_a_fresh_scope_is_not_affected_by_an_expired_one(self):
        with limit_scope(L()):
            _BUDGET.get().deadline = time.monotonic() - 1
        with limit_scope(L()):
            assert _recurse(0) == 0


# ---------------------------------------
# evaluator integration
# ---------------------------------------

class TestEvaluatorUnderLimits:
    # depth of 'not x n + exists(query)':
    #   n NotExpr nodes + 1 Comparison (resolve_expression) + 1 call exists (resolve_call) = n + 2
    def test_nested_not_at_the_limit_passes(self):
        with limit_scope(L(max_recurse_depth=5)):
            evaluate("r := p: " + "not " * 3 + "exists(query)")        # 5 levels

    def test_nested_not_over_the_limit_raises(self):
        with limit_scope(L(max_recurse_depth=5)):
            with pytest.raises(LimitError):
                evaluate("r := p: " + "not " * 4 + "exists(query)")    # 6 levels

    def test_default_limits_stop_a_deeply_nested_rule(self):
        with limit_scope():
            with pytest.raises(LimitError):
                evaluate("r := p: " + "not " * 50 + "exists(query)")

    def test_the_same_rule_is_fine_without_a_scope(self):
        evaluate("r := p: " + "not " * 50 + "exists(query)")

    # depth of 'len(lower(header("X"))) > 1': comparison 1 + len 2 + lower 3 + header 4
    def test_nested_calls_count_towards_the_depth(self):
        req = Request("GET", "/", headers={"X": "abc"})
        text = 'r := p: len(lower(header("X"))) > 1'
        with limit_scope(L(max_recurse_depth=4)):
            assert evaluate(text, req).satisfied is True
        with limit_scope(L(max_recurse_depth=3)):
            with pytest.raises(LimitError):
                evaluate(text, req)

    def test_expired_deadline_stops_the_evaluation(self):
        with limit_scope(L()):
            _BUDGET.get().deadline = time.monotonic() - 1
            with pytest.raises(LimitError) as info:
                evaluate('r := p: method == "GET"')
        assert "timeout" in info.value.message

    def test_limit_error_is_not_turned_into_a_dsl_error(self):
        with limit_scope(L(max_recurse_depth=0)):
            with pytest.raises(LimitError) as info:
                evaluate('r := p: method == "GET"')
        assert not isinstance(info.value, (ValueError, DslComparisonError))

    def test_normal_rules_pass_under_default_limits(self):
        with limit_scope():
            v = evaluate('r := p: method == "GET" and path starts_with "/" or exists(query)')
        assert v.satisfied is True


# ---------------------------------------
# regex timeout (the regex step of 'matches')
# ---------------------------------------

class _FakePattern:
    """stands in for a compiled regex, records the timeout it was called with"""

    def __init__(self, calls, error=None):
        self.calls = calls
        self.error = error

    def match(self, text, timeout=None):
        self.calls.append(timeout)
        if self.error is not None:
            raise self.error
        return None


class TestRegexTimeout:
    def test_regex_timeout_becomes_a_comparison_error(self, monkeypatch):
        calls = []
        monkeypatch.setattr(evaluator_mod.regex, "compile",
                            lambda pattern: _FakePattern(calls, TimeoutError()))
        with pytest.raises(DslComparisonError) as info:
            evaluate('r := p: path matches "x"')
        assert "timeout" in str(info.value)
        assert len(calls) == 1

    def test_regex_receives_a_timeout(self, monkeypatch):
        calls = []
        monkeypatch.setattr(evaluator_mod.regex, "compile",
                            lambda pattern: _FakePattern(calls))
        evaluate('r := p: path matches "x"')
        assert calls and calls[0] is not None

    @pytest.mark.xfail(strict=True, reason=(
        "REGEX_TIMEOUT is in milliseconds (1000, see REQUEST_TIMEOUT = 2000 + REGEX_TIMEOUT), "
        "but regex's match(timeout=...) takes SECONDS, so a regex may run for ~17 minutes. "
        "Fix: pass REGEX_TIMEOUT / 1000"))
    def test_regex_timeout_is_passed_in_seconds(self, monkeypatch):
        calls = []
        monkeypatch.setattr(evaluator_mod.regex, "compile",
                            lambda pattern: _FakePattern(calls))
        evaluate('r := p: path matches "x"')
        assert calls[0] <= LIMITS.request_timeout / 1000
