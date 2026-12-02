from dataclasses import dataclass
from typing import Optional

from apivalidator.dsl.limits import LIMITS, LimitError
from apivalidator.dsl.dslast import Rule as AstRule
from apivalidator.dsl.parser import parse
from apivalidator.dsl.parser import DslSyntaxError

__all__ = [
    "Verdict",
    "SourceChecker",
]


@dataclass
class Verdict:
    """result of checking a dsl source: either a parsed rule or an error description"""
    is_valid: bool = False
    what: str = ""  # human-readable error, empty when valid
    line: Optional[int] = None  # error position, only for syntax errors
    column: Optional[int] = None
    rule: Optional[AstRule] = None  # parsed rule, only when valid


class SourceChecker:
    """checks a raw dsl source: length limit first, then syntax"""

    @staticmethod
    def check(dsl_source: str) -> Verdict:
        """
        :param dsl_source: raw rule text from the request
        :return: a Verdict; never raises for bad user input
        """
        try:
            if len(dsl_source) > LIMITS.max_rule_len:
                raise LimitError(
                    f"rule is too long: {len(dsl_source)} chars, "
                    f"at most {LIMITS.max_rule_len} allowed",
                    LIMITS,
                )

            rule = parse(dsl_source)
        except DslSyntaxError as e:
            return Verdict(what=e.message, line=e.line, column=e.column)
        except LimitError as e:
            return Verdict(what=e.message)

        return Verdict(is_valid=True, rule=rule, what="OK")
