import json
import h11
from urllib.parse import urlsplit, parse_qs
from dataclasses import dataclass
from typing import List

from apivalidator.peers.models import Peer as PeerModel
from apivalidator.dsl.evaluator import _MISSING, Verdict, Request as DslRequest
from apivalidator.rules.models import Rule as RuleModel
from apivalidator.dsl.evaluator import Evaluator
from apivalidator.dsl.parser import parse
from apivalidator.dsl.dslast import Rule as DslRule


@dataclass
class CheckResponse:
    """result of a check: the verdict and the rules it was made with"""
    verdict: Verdict
    snapshot: List[str]  # dsl sources of the rules that were active at the moment of the check


class Checker:
    """
    the business logic of a check: turns a raw http text into a dsl request
    and checks it against the active rules of a peer
    """

    @staticmethod
    def parse_raw_http(raw: str) -> DslRequest:
        """
        parses a raw http/1.1 request text into a request the dsl can work with
        :param raw: request text, line breaks may be '\\n' or '\\r\\n'
        :return: DslRequest; the body is _MISSING if the request has none
        :raises ValueError: if the text is incomplete, or the body is not valid json
        :raises h11.ProtocolError: if the text is not a valid http request
                                   (for example, there is no Host header)
        """
        conn = h11.Connection(h11.SERVER)
        # http requires '\r\n', but clients usually send '\n': normalize both to '\r\n'
        conn.receive_data(raw.replace("\r\n", "\n").replace("\n", "\r\n").encode())
        req = conn.next_event()
        if not isinstance(req, h11.Request):
            raise ValueError("incomplete http request")

        body = b""
        while isinstance(ev := conn.next_event(), h11.Data):
            body += bytes(ev.data)

        parts = urlsplit(req.target.decode())
        return DslRequest(
            method=req.method.decode(),
            path=parts.path,
            query={k: tuple(v) for k, v in parse_qs(parts.query).items()},
            headers={k.decode(): v.decode() for k, v in req.headers},
            body=json.loads(body) if body else _MISSING,
        )

    @staticmethod
    def check(target: PeerModel, request: DslRequest) -> CheckResponse:
        """
        checks a request against all active rules of the target.
        stops at the first violated rule
        :param target: the peer whose rules are applied
        :param request: the parsed request being checked
        :return: CheckResponse; the verdict is satisfied if the target has no active rules
                 or every rule is satisfied
        """
        active_rules = RuleModel.objects.filter(creator=target, is_active=True)
        if not active_rules.exists():
            return CheckResponse(
                verdict=Verdict(satisfied=True, what=["target has no active rules"]),
                snapshot=[]
            )
        evaluator = Evaluator()
        rules_to_check = list(active_rules)
        snapshot = [r.source for r in rules_to_check]
        for rule in rules_to_check:
            verdict = evaluator.evaluate(rule=parse(rule.source), req=request)
            if not verdict.satisfied:
                return CheckResponse(verdict=verdict, snapshot=snapshot)
        return CheckResponse(
            verdict=Verdict(satisfied=True, what=["all rules are satisfied"]),
            snapshot=snapshot
        )

    @staticmethod
    def dry_run(source: str, request: DslRequest) -> CheckResponse:
        """

        :param source:
        :param request:
        :return:
        """
        evaluator = Evaluator()
        rule = parse(source)
        verdict = evaluator.evaluate(rule=rule, req=request)
        snapshot = [source]
        if not verdict.satisfied:
            return CheckResponse(verdict=verdict, snapshot=snapshot)
        return CheckResponse(
            verdict=Verdict(satisfied=True, what=["rule is satisfied"]),
            snapshot=snapshot
        )
