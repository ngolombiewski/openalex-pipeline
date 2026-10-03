from __future__ import annotations

import inspect
from io import StringIO
import traceback
from urllib.parse import quote, quote_plus

import pytest
import requests
import responses

from openalex_pipeline.extraction import connector
from openalex_pipeline.extraction.connector import fetch_page
from openalex_pipeline.extraction.exceptions import (
    DailyLimitReached,
    NonRetryableError,
    RetryExhausted,
)

QUERY = "works?filter=publication_year:1980&per_page=200"
API_KEY = "test-key"
URL = "https://api.openalex.org/works"


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    # Disable backoff sleeps so retry tests stay fast.
    monkeypatch.setattr(connector, "sleep", lambda _: None)


def test_fetch_page_contract_signature() -> None:
    signature = inspect.signature(fetch_page)

    assert list(signature.parameters) == ["query", "cursor", "api_key"]
    assert signature.parameters["query"].annotation == "str"
    assert signature.parameters["cursor"].annotation == "str"
    assert signature.parameters["api_key"].annotation == "str"
    assert signature.return_annotation == "tuple[list[dict], str | None, int]"


@responses.activate
def test_fetch_page_returns_records_next_cursor_and_meta_count() -> None:
    responses.add(
        responses.GET,
        URL,
        json={
            "meta": {"count": 2, "next_cursor": "cursor-2"},
            "results": [{"id": "W1"}, {"id": "W2"}],
        },
        status=200,
    )

    records, next_cursor, count = fetch_page(QUERY, "*", API_KEY)

    assert records == [{"id": "W1"}, {"id": "W2"}]
    assert next_cursor == "cursor-2"
    assert count == 2

    actual_url = responses.calls[0].request.url
    assert actual_url is not None
    assert "filter=publication_year" in actual_url
    assert "api_key=test-key" in actual_url
    # cursor must be a URL-encoded query parameter, not interpolated into the path.
    assert "cursor=%2A" in actual_url


@responses.activate
def test_fetch_page_normalizes_missing_next_cursor_to_none() -> None:
    responses.add(
        responses.GET,
        URL,
        json={"meta": {"count": 1}, "results": [{"id": "W1"}]},
        status=200,
    )

    _records, next_cursor, _count = fetch_page(QUERY, "*", API_KEY)

    assert next_cursor is None


@responses.activate
def test_fetch_page_normalizes_null_next_cursor_to_none() -> None:
    responses.add(
        responses.GET,
        URL,
        json={
            "meta": {"count": 1, "next_cursor": None},
            "results": [{"id": "W1"}],
        },
        status=200,
    )

    _records, next_cursor, _count = fetch_page(QUERY, "*", API_KEY)

    assert next_cursor is None


@responses.activate
def test_fetch_page_zero_result_year_returns_empty_tuple() -> None:
    responses.add(
        responses.GET,
        URL,
        json={"meta": {"count": 0}, "results": []},
        status=200,
    )

    assert fetch_page(QUERY, "*", API_KEY) == ([], None, 0)


@responses.activate
def test_fetch_page_raises_non_retryable_on_malformed_json_body() -> None:
    responses.add(responses.GET, URL, body="not valid json", status=200)

    with pytest.raises(NonRetryableError, match="malformed 200"):
        fetch_page(QUERY, "*", API_KEY)


@responses.activate
def test_fetch_page_raises_non_retryable_on_missing_key_in_200_body() -> None:
    # A 200 body without "results" (e.g. an API error envelope) must not leak KeyError.
    responses.add(
        responses.GET,
        URL,
        json={"error": "internal", "message": "something went wrong"},
        status=200,
    )

    with pytest.raises(NonRetryableError, match="malformed 200"):
        fetch_page(QUERY, "*", API_KEY)


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"results": [], "meta": None},
        {"results": [], "meta": []},
    ],
)
@responses.activate
def test_fetch_page_raises_non_retryable_on_wrong_200_body_shape(
    body: object,
) -> None:
    responses.add(responses.GET, URL, json=body, status=200)

    with pytest.raises(NonRetryableError, match="malformed 200"):
        fetch_page(QUERY, "*", API_KEY)


@responses.activate
def test_fetch_page_raises_daily_limit_on_429() -> None:
    responses.add(responses.GET, URL, json={"error": "rate limit"}, status=429)

    with pytest.raises(DailyLimitReached):
        fetch_page(QUERY, "*", API_KEY)


@pytest.mark.parametrize("status", [301, 400, 404, 422])
@responses.activate
def test_fetch_page_raises_non_retryable_on_301_and_4xx_except_403_and_429(
    status: int,
) -> None:
    responses.add(responses.GET, URL, json={"error": "bad"}, status=status)

    with pytest.raises(NonRetryableError):
        fetch_page(QUERY, "*", API_KEY)


@responses.activate
def test_fetch_page_retries_5xx_then_succeeds() -> None:
    responses.add(responses.GET, URL, status=500)
    responses.add(responses.GET, URL, status=502)
    responses.add(
        responses.GET,
        URL,
        json={"meta": {"count": 1, "next_cursor": None}, "results": [{"id": "W1"}]},
        status=200,
    )

    records, next_cursor, count = fetch_page(QUERY, "*", API_KEY)

    assert records == [{"id": "W1"}]
    assert next_cursor is None
    assert count == 1
    assert len(responses.calls) == 3


@responses.activate
def test_fetch_page_retries_403_then_succeeds() -> None:
    responses.add(responses.GET, URL, status=403)
    responses.add(
        responses.GET,
        URL,
        json={"meta": {"count": 0}, "results": []},
        status=200,
    )

    assert fetch_page(QUERY, "*", API_KEY) == ([], None, 0)
    assert len(responses.calls) == 2


@responses.activate
def test_fetch_page_raises_retry_exhausted_after_max_retries_of_5xx() -> None:
    for _ in range(connector._MAX_RETRIES):
        responses.add(responses.GET, URL, status=500)

    with pytest.raises(RetryExhausted):
        fetch_page(QUERY, "*", API_KEY)

    assert len(responses.calls) == connector._MAX_RETRIES


@pytest.mark.parametrize("error_type", [requests.ConnectionError, requests.Timeout])
@pytest.mark.parametrize("recover", [False, True])
def test_network_diagnostics_exclude_credentials(
    monkeypatch: pytest.MonkeyPatch, error_type: type[Exception], recover: bool
) -> None:
    secret = "SYNTHETIC key/+?=&"
    echoed = f"{secret} {quote(secret, safe='')} {quote_plus(secret)}"
    calls = 0
    sleeps: list[float] = []
    logs = StringIO()

    def get(*args, **kwargs):
        nonlocal calls
        calls += 1
        if recover and calls == 3:
            response = requests.Response()
            response.status_code = 200
            response._content = b'{"meta":{"count":0},"results":[]}'
            return response
        raise error_type(f"failed URL {URL}?api_key={echoed}")

    monkeypatch.setattr(connector.requests, "get", get)
    monkeypatch.setattr(connector, "sleep", sleeps.append)
    sink = connector.logger.add(logs, format="{message}")
    connector.logger.enable("openalex_pipeline.extraction")
    try:
        if recover:
            assert fetch_page(QUERY, "*", secret) == ([], None, 0)
            diagnostic = logs.getvalue()
            assert calls == 3
            assert sleeps == [1.0, 2.0]
        else:
            with pytest.raises(RetryExhausted) as caught:
                fetch_page(QUERY, "*", secret)
            diagnostic = logs.getvalue() + "".join(
                traceback.format_exception(caught.value)
            )
            assert calls == 5
            assert sleeps == [1.0, 2.0, 4.0, 8.0]
            assert "exhausted 5 retries" in diagnostic
        assert error_type.__name__ in diagnostic
        assert "fetch attempt 1/5" in diagnostic
        for value in (secret, quote(secret, safe=""), quote_plus(secret)):
            assert value not in diagnostic
    finally:
        connector.logger.remove(sink)
        connector.logger.disable("openalex_pipeline.extraction")


@pytest.mark.parametrize("status", [200, 301, 400, 403, 429, 500])
@responses.activate
def test_response_diagnostics_exclude_echoed_credentials(status: int) -> None:
    secret = "SYNTHETIC key/+?=&"
    echoed = f"{secret} {quote(secret, safe='')} {quote_plus(secret)}"
    responses.add(responses.GET, URL, body=echoed, status=status)

    with pytest.raises(
        (NonRetryableError, DailyLimitReached, RetryExhausted)
    ) as caught:
        fetch_page(QUERY, echoed, secret)

    diagnostic = "".join(traceback.format_exception(caught.value))
    assert str(status) in diagnostic
    for value in (secret, quote(secret, safe=""), quote_plus(secret)):
        assert value not in diagnostic
