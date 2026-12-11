"""
tests for Checker.parse_raw_http: raw http text -> DslRequest.
no database is needed here
"""
import h11
import pytest

from apivalidator.checks.services import Checker
from apivalidator.dsl.evaluator import _MISSING

parse = Checker.parse_raw_http


# ---------------------------------------------------------------- valid input

def test_simple_get():
    req = parse("GET /api/users HTTP/1.1\nHost: example.com\n\n")

    assert req.method == "GET"
    assert req.path == "/api/users"
    assert req.query == {}
    assert req.body is _MISSING


def test_crlf_and_lf_line_breaks_give_the_same_result():
    lf = parse("GET /a HTTP/1.1\nHost: h\n\n")
    crlf = parse("GET /a HTTP/1.1\r\nHost: h\r\n\r\n")

    assert lf == crlf


def test_query_is_split_from_the_path():
    req = parse("GET /api/users?id=1&sort=name HTTP/1.1\nHost: h\n\n")

    assert req.path == "/api/users"
    assert req.query == {"id": ("1",), "sort": ("name",)}


def test_repeated_query_key_keeps_all_values_in_a_tuple():
    req = parse("GET /a?x=1&x=2 HTTP/1.1\nHost: h\n\n")

    assert req.query == {"x": ("1", "2")}


def test_query_values_are_percent_decoded():
    req = parse("GET /a?q=hello%20world HTTP/1.1\nHost: h\n\n")

    assert req.query == {"q": ("hello world",)}


def test_fragment_is_not_part_of_the_path():
    assert parse("GET /p#frag HTTP/1.1\nHost: h\n\n").path == "/p"


def test_absolute_form_target_keeps_only_path_and_query():
    req = parse("GET http://example.com/p?q=1 HTTP/1.1\nHost: example.com\n\n")

    assert req.path == "/p"
    assert req.query == {"q": ("1",)}


def test_header_names_are_lower_cased():
    req = parse("GET /a HTTP/1.1\nHost: h\nX-Api-Key: secret\n\n")

    assert req.headers["x-api-key"] == "secret"
    assert req.header("X-API-KEY") == "secret"


def test_json_body_is_parsed():
    req = parse('POST /a HTTP/1.1\nHost: h\nContent-Length: 15\n\n{"name": "bob"}')

    assert req.method == "POST"
    assert req.body == {"name": "bob"}
    assert req.body_at(("name",)) == "bob"


def test_chunked_json_body_is_parsed():
    raw = 'POST /a HTTP/1.1\nHost: h\nTransfer-Encoding: chunked\n\n7\n{"a":1}\n0\n\n'

    assert parse(raw).body == {"a": 1}


def test_request_without_body_has_missing_body_not_none():
    # _MISSING (no body) is different from None (a json null)
    assert parse("POST /a HTTP/1.1\nHost: h\n\n").body is _MISSING


def test_json_null_body_is_none_not_missing():
    req = parse("POST /a HTTP/1.1\nHost: h\nContent-Length: 4\n\nnull")

    assert req.body is None


# ---------------------------------------------------------------- invalid input

@pytest.mark.parametrize("raw", [
    "",                                   # nothing at all
    "hello world",                        # no line break, headers never end
    "GET /a HTTP/1.1\nHost: h\n",         # no empty line after the headers
])
def test_incomplete_text_raises_value_error(raw):
    with pytest.raises(ValueError, match="incomplete"):
        parse(raw)


@pytest.mark.parametrize("raw", [
    "GET /a HTTP/1.1\n\n",                # HTTP/1.1 requires the Host header
    "hello world\n\n",                    # complete, but not an http request
])
def test_malformed_request_raises_h11_protocol_error(raw):
    # h11.ProtocolError is not a ValueError: the serializer has to catch both
    with pytest.raises(h11.ProtocolError):
        parse(raw)


def test_invalid_json_body_raises_value_error():
    with pytest.raises(ValueError):
        parse("POST /a HTTP/1.1\nHost: h\nContent-Length: 3\n\n{x}")


def test_h11_protocol_error_is_not_a_value_error():
    # documents why the serializer catches two exception types
    assert not issubclass(h11.ProtocolError, ValueError)


# ---------------------------------------------------------------- known gaps

@pytest.mark.xfail(strict=True, reason="a body shorter than Content-Length is silently accepted")
def test_body_shorter_than_content_length_is_rejected():
    with pytest.raises(ValueError):
        parse('POST /a HTTP/1.1\nHost: h\nContent-Length: 20\n\n{"a": 1}')
