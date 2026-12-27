"""``scripts/reach_rate_limit.py``: how many requests it sends, where it stops, what it prints.

X's answers are the recorded credit balance, ``get_usage_credits/balance``, and refusals that a
test builds from the snapshot, each marked where it is built. Core's plugin gives ``X_API_KEY`` a
placeholder and lifts the client's pace, so no test waits.
"""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import httpx
import pytest
import respx
from xippios.core.testing import (
    ReplayFixture,
    fixture_path,
    load_fixture,
    response_from_fixture,
)

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "reach_rate_limit.py"
FIXTURES = Path(__file__).parent / "fixtures"
RATE_LIMITS = ROOT / "docs" / "upstream" / "pages" / "rate-limits.md"
URL = "https://api.x.com/2/usage/credits"


@pytest.fixture(scope="module")
def reach() -> ModuleType:
    spec = importlib.util.spec_from_file_location("reach_rate_limit", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def balance() -> httpx.Response:
    return response_from_fixture(
        load_fixture(fixture_path(FIXTURES, "get_usage_credits", "balance"))
    )


def test_it_sends_thirty_requests_at_most(
    reach: ModuleType, replay_fixture: ReplayFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    """Thirty, the limit that X reported on the operation, and no more where X refuses none: the
    recorder's request is the one past it. Each is printed with its status and its limit."""
    route = replay_fixture("get_usage_credits", "balance")
    assert reach.main() == 0
    assert route.call_count == reach.MOST == 30
    out = capsys.readouterr().out
    assert "estimate: no price" in out
    for number in (1, 30):
        assert (
            f"\n{number}: HTTP 200, x-rate-limit-limit: 30, x-rate-limit-remaining: 29, "
            "x-rate-limit-reset: 1796398123\n"
        ) in out
    assert "\n31:" not in out
    assert "requests sent: 30" in out


def test_it_prints_nothing_of_the_balance(
    reach: ModuleType, replay_fixture: ReplayFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    """The balance is the paying account's money, so no name and no figure of it is printed."""
    replay_fixture("get_usage_credits", "balance")
    reach.main()
    out = capsys.readouterr().out
    for part in ("balance", "grant", "12.5", "13.75", "1.25"):
        assert part in balance().text, part
        assert part not in out, part


def test_it_stops_at_the_first_429(
    reach: ModuleType, respx_mock: respx.MockRouter, capsys: pytest.CaptureFixture[str]
) -> None:
    """The recorder's request then follows inside the same window, so the status is 0.

    NOT RECORDED: the 429 of ``pages/rate-limits.md``, its body the page's "Example 429
    response" read from the snapshot and its headers the page's (conventions §10, kind 1).
    """
    page = RATE_LIMITS.read_text(encoding="utf-8")
    body = page.partition('title="Example 429 response"')[2].split("```")[0].partition("\n")[2]
    refused = httpx.Response(
        429,
        content=body.encode(),
        headers={
            "content-type": "application/problem+json",
            "retry-after": str(json.loads(body)["retry_after"]),
            "x-rate-limit-remaining": "0",
        },
    )
    route = respx_mock.get(URL).mock(side_effect=[balance(), balance(), refused])
    assert reach.main() == 0
    assert route.call_count == 3
    out = capsys.readouterr().out
    assert "\n3: HTTP 429, retry-after: 42, x-rate-limit-remaining: 0\n" in out
    assert "requests sent: 3" in out


def test_it_stops_at_another_refusal(
    reach: ModuleType, respx_mock: respx.MockRouter, capsys: pytest.CaptureFixture[str]
) -> None:
    """Any other answer than the balance or a 429 ends the run with the status 1, so that a
    command chained to it records nothing.

    NOT RECORDED: the 503 that ``pages/response-codes-and-errors.md`` documents, in the shape of
    the recorded 401 (conventions §10, kind 2).
    """
    unavailable = {
        "title": "Service Unavailable",
        "type": "about:blank",
        "status": 503,
        "detail": "Service Unavailable",
    }
    route = respx_mock.get(URL).mock(
        side_effect=[balance(), httpx.Response(503, json=unavailable), balance()]
    )
    assert reach.main() == 1
    assert route.call_count == 2, "a refused request is not sent again"
    out = capsys.readouterr().out
    assert "\n2: HTTP 503\n" in out
    assert "requests sent: 2" in out


def test_it_stops_at_a_failure_in_transit(
    reach: ModuleType, respx_mock: respx.MockRouter, capsys: pytest.CaptureFixture[str]
) -> None:
    """The error is printed by its class, and the request counts as sent."""
    route = respx_mock.get(URL).mock(side_effect=httpx.ConnectError("made-up failure"))
    assert reach.main() == 1
    assert route.call_count == 1
    out = capsys.readouterr().out
    assert "\n1: TransportError\n" in out
    assert "requests sent: 1" in out


def test_it_sends_nothing_without_the_key(
    reach: ModuleType,
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The estimate is printed first, so a run without the key shows what a run with it sends."""
    monkeypatch.delenv("X_API_KEY")
    assert reach.main() == 1
    assert respx_mock.calls.call_count == 0
    out = capsys.readouterr().out
    assert out == (
        "estimate: no price; docs/upstream/pages/pricing.md states none for GET "
        "/2/usage/credits; 30 requests at most\n"
        "nothing sent: X_API_KEY is not set\n"
    )
