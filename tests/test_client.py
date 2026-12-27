"""``classify`` and the one attempt: X's recorded refusals, and the answers no recording holds.

The 401, the five 400s, the 429 of a spent window of 15 minutes and the unknown ids' 200s are
recorded (``tests/fixtures/``): a List id X does not find is answered with HTTP 200 and a
problem, like a user id, not with a 404. No 429 of a limit of 24 hours, no usage cap, no 404
and no 5xx was recorded, since none can be provoked without using up a day's limit or the
spending limit. Those tests build the answer that
``pages/response-codes-and-errors.md`` and ``pages/rate-limits.md`` document, or change a
recorded one, and each says which (conventions §10): they test what the source does with it,
not that X sends it. Last, the client sends one request a second and each request once.
"""

import json
import time
from email.utils import parsedate_to_datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import respx
from xippios.core import (
    InvalidRequestError,
    NotFoundError,
    RateLimitError,
    UpstreamError,
    error_from_response,
)
from xippios.core.testing import (
    CLOCK_SLACK,
    ReplayFixture,
    fixture_path,
    load_fixture,
    response_from_fixture,
)

from xippios.x import _client, api, tasks
from xippios.x._client import (
    BILLING_CYCLE,
    RATE_LIMIT_WINDOW,
    classify,
    client,
    config,
)

pytestmark = pytest.mark.anyio

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://api.x.com/2/users/by?usernames=USDA"
PROBLEM = "application/problem+json"
SLACK = CLOCK_SLACK.total_seconds()
"""A host's clock can step back about two seconds (core's ``CLOCK_SLACK``)."""
UNAVAILABLE = {
    "title": "Service Unavailable",
    "type": "about:blank",
    "status": 503,
    "detail": "Service Unavailable",
}
"""The documented 503 in the shape of the recorded 401, the generic error's."""


def recorded(wrapper: str, case: str) -> httpx.Response:
    return response_from_fixture(load_fixture(fixture_path(FIXTURES, wrapper, case)))


def answer(
    status: int, body: object, *, headers: dict[str, str] | None = None, kind: str = PROBLEM
) -> httpx.Response:
    """An answer that the calling test composes or changes, and whose kind it names."""
    return httpx.Response(
        status,
        content=json.dumps(body).encode(),
        headers={"content-type": kind, **(headers or {})},
        request=httpx.Request("GET", URL),
    )


def problem(name: str, status: int) -> dict[str, object]:
    """A problem in the shape of the recorded 401, its ``type`` one that the page's "Error
    types" lists, with the status beside it."""
    return {
        "title": name.replace("-", " ").title(),
        "detail": f"A {name} problem.",
        "type": f"https://api.x.com/2/problems/{name}",
        "status": status,
    }


def test_the_wrong_keys_401_falls_through_to_cores_auth_error() -> None:
    response = recorded("get_users_by_usernames", "wrong_key")
    assert classify(response) is None
    error = error_from_response(response, source="x")
    assert type(error).__name__ == "AuthError"


@pytest.mark.parametrize(
    ("case", "words"),
    [
        (("get_users_by_usernames", "username_too_long"), "does not match ^[A-Za-z0-9_]{1,15}$"),
        (("get_posts_counts_all", "granularity_week"), "is not one of [minute,hour,day]"),
        (("get_posts_counts_recent", "granularity_week"), "is not one of [minute,hour,day]"),
        (("search_posts_recent", "unbalanced_parenthesis"), "mismatched input '<EOF>'"),
        (("search_posts_all", "unbalanced_parenthesis"), "mismatched input '<EOF>'"),
    ],
)
def test_a_recorded_400_is_an_invalid_request(case: tuple[str, str], words: str) -> None:
    error = classify(recorded(*case))
    assert isinstance(error, InvalidRequestError)
    assert "HTTP 400" in str(error)
    assert "Invalid Request" in str(error)
    assert words in str(error)
    assert "?" not in str(error), "the query is never quoted"


def test_a_200_with_errors_is_the_page_not_an_error() -> None:
    """The unknown ids' answers: a resource-not-found problem and no data, in an HTTP 200."""
    assert classify(recorded("get_users_posts", "unknown_id")) is None
    assert classify(recorded("get_lists_posts", "unknown_id")) is None
    assert classify(recorded("get_lists_members", "unknown_id")) is None
    assert classify(recorded("get_lists_by_id", "unknown_id")) is None
    assert classify(recorded("get_users_by_usernames", "partial_errors")) is None


@pytest.mark.parametrize(
    "case",
    [
        ("get_users_by_usernames", "three_accounts"),
        ("get_users_by_usernames", "xdevelopers_post_fields"),
        ("search_posts_recent", "usda_ten"),
        ("get_posts_counts_recent", "usda_by_day"),
        ("get_lists_posts", "xdevelopers_list_ten"),
        ("get_lists_members", "xdevelopers_list_ten"),
    ],
)
def test_successes_are_never_errors(case: tuple[str, str]) -> None:
    assert classify(recorded(*case)) is None


def test_a_404_is_not_found() -> None:
    """NOT RECORDED: the 404 and its ``resource-not-found`` problem, which
    ``pages/response-codes-and-errors.md`` documents, composed in the shape of the recorded
    401 (conventions §10, kind 2)."""
    error = classify(answer(404, problem("resource-not-found", 404)))
    assert isinstance(error, NotFoundError)
    assert "GET /2/users/by" in str(error)


def test_a_resource_not_found_problem_is_not_found_at_any_4xx() -> None:
    """NOT RECORDED: ``get_users_posts/unknown_id``, a 200, served at HTTP 410 (conventions
    §10, kind 4)."""
    body = json.loads(recorded("get_users_posts", "unknown_id").content)
    assert isinstance(classify(answer(410, body)), NotFoundError)


def test_an_invalid_request_problem_is_an_invalid_request_at_any_4xx() -> None:
    """NOT RECORDED: ``get_users_by_usernames/username_too_long``, a 400, served at HTTP 422
    (conventions §10, kind 4)."""
    body = json.loads(recorded("get_users_by_usernames", "username_too_long").content)
    assert isinstance(classify(answer(422, body)), InvalidRequestError)


def test_the_problem_type_is_read_on_either_host() -> None:
    """NOT RECORDED: ``get_users_by_usernames/username_too_long`` served at HTTP 422, its
    ``type`` on ``api.twitter.com``, where the OpenAPI document writes its rule problems
    (conventions §10, kind 4)."""
    body = json.loads(recorded("get_users_by_usernames", "username_too_long").content)
    body["type"] = body["type"].replace("https://api.x.com/", "https://api.twitter.com/")
    assert body["type"] == "https://api.twitter.com/2/problems/invalid-request"
    assert isinstance(classify(answer(422, body)), InvalidRequestError)


async def test_the_recorded_429_waits_its_retry_after(replay_fixture: ReplayFixture) -> None:
    """X's 429 of the spent limit of the credit balance: the wait is the header's, whatever the
    clock of the host says about the reset, and the request goes once."""
    route = replay_fixture("get_usage_credits", "rate_limited")
    with pytest.raises(RateLimitError) as raised:
        await api.get_usage_credits()
    assert route.call_count == 1
    assert raised.value.retry_after == 868.0
    assert "(HTTP 429 from GET /2/usage/credits): Too Many Requests; " in str(raised.value)
    assert "the per-app limit of 30 requests per 15 minutes" in str(raised.value)
    assert str(raised.value).endswith("(in 868 seconds). The limit resets in 868 s.")


def test_the_recorded_429_resets_when_its_retry_after_says(monkeypatch: pytest.MonkeyPatch) -> None:
    """``x-rate-limit-reset`` gives the same wait at the second in which X answered, its ``date``.

    NOT RECORDED: ``get_usage_credits/rate_limited`` without its ``retry-after`` (conventions §10,
    kind 4).
    """
    response = recorded("get_usage_credits", "rate_limited")
    stated = float(response.headers.pop("retry-after"))
    answered = parsedate_to_datetime(response.headers["date"]).timestamp()
    monkeypatch.setattr(_client, "time", SimpleNamespace(time=lambda: answered))
    error = classify(response)
    assert isinstance(error, RateLimitError)
    assert error.retry_after == stated == 868.0


def test_a_429_of_a_day_waits_the_day_and_not_the_window() -> None:
    """NOT RECORDED: the 429 of a limit of 24 hours that ``pages/rate-limits.md`` documents, with
    its ``retry-after`` and without it, where the page's "Recovery strategy" falls back to "the
    24-hour reset header", in the shape of the recorded 401 (conventions §10, kind 2)."""
    now = int(time.time())
    window = {"x-rate-limit-remaining": "899", "x-rate-limit-reset": str(now + 600)}
    day = {"x-app-limit-24hour-remaining": "0", "x-app-limit-24hour-reset": str(now + 40_000)}
    stated = classify(
        answer(429, problem("rate-limit-exceeded", 429), headers={**window, "retry-after": "40000"})
    )
    assert isinstance(stated, RateLimitError)
    assert stated.retry_after == 40_000.0
    fallen_back = classify(
        answer(429, problem("rate-limit-exceeded", 429), headers={**window, **day})
    )
    assert isinstance(fallen_back, RateLimitError)
    assert fallen_back.retry_after is not None
    assert 40_000 - SLACK <= fallen_back.retry_after <= 40_000 + SLACK


@pytest.mark.parametrize(
    ("limits", "wait"),
    [
        pytest.param(
            {"x-app-limit-24hour": (0, 3_000), "x-user-limit-24hour": (0, 40_000)},
            40_000,
            id="two of a day",
        ),
        pytest.param(
            {"x-app-limit-24hour": (0, 300), "x-rate-limit": (0, 600)},
            600,
            id="one of a day that resets before the window",
        ),
        pytest.param(
            {"x-app-limit-24hour": (0, -60), "x-rate-limit": (899, 600)},
            600,
            id="one of a day whose reset is past",
        ),
    ],
)
def test_a_429_without_retry_after_waits_the_longest_of_the_spent_limits(
    limits: dict[str, tuple[int, int]], wait: int
) -> None:
    """A limit is spent at ``-remaining`` 0, and a reset in the past yields to one to come.

    NOT RECORDED: the 429 that ``pages/rate-limits.md`` documents, with the headers that it
    documents for each limit but ``retry-after``, in the shape of the recorded 401 (conventions
    §10, kind 2). The page shows no answer with two limits spent.
    """
    now = int(time.time())
    headers = {
        f"{name}-{part}": str(value)
        for name, (remaining, reset) in limits.items()
        for part, value in (("remaining", remaining), ("reset", now + reset))
    }
    error = classify(answer(429, problem("rate-limit-exceeded", 429), headers=headers))
    assert isinstance(error, RateLimitError)
    assert error.retry_after is not None
    assert wait - SLACK <= error.retry_after <= wait + SLACK


def test_a_429_without_retry_after_waits_until_x_rate_limit_reset() -> None:
    """The window's reset, also where a limit of 24 hours has requests left.

    NOT RECORDED: the 429 that ``pages/rate-limits.md`` documents, its body under "Handling rate
    limits" and its headers but for ``retry-after`` (conventions §10, kind 2).
    """
    now = int(time.time())
    body = {"errors": [{"code": 88, "message": "Rate limit exceeded"}]}
    headers = {
        "x-rate-limit-reset": str(now + 120),
        "x-app-limit-24hour-remaining": "7",
        "x-app-limit-24hour-reset": str(now + 40_000),
    }
    error = classify(answer(429, body, headers=headers, kind="application/json"))
    assert isinstance(error, RateLimitError)
    assert error.retry_after is not None
    assert 120 - SLACK <= error.retry_after <= 120 + SLACK
    assert "Rate limit exceeded" in str(error)


def test_a_429_past_its_reset_waits_nothing() -> None:
    """NOT RECORDED: the documented 429 with its documented ``rate-limit-exceeded`` problem, in
    the shape of the recorded 401, its window's reset past (conventions §10, kind 2)."""
    reset = int(time.time()) - 60
    error = classify(
        answer(429, problem("rate-limit-exceeded", 429), headers={"x-rate-limit-reset": str(reset)})
    )
    assert isinstance(error, RateLimitError)
    assert error.retry_after == 0.0


@pytest.mark.parametrize("headers", [{}, {"retry-after": "soon", "x-rate-limit-reset": "soon"}])
def test_a_429_without_a_readable_reset_waits_the_window(headers: dict[str, str]) -> None:
    """NOT RECORDED: the documented 429 with its ``rate-limit-exceeded`` problem, in the shape
    of the recorded 401, without its documented headers, and with two that are no time
    (conventions §10, kind 2)."""
    error = classify(answer(429, problem("rate-limit-exceeded", 429), headers=headers))
    assert isinstance(error, RateLimitError)
    assert error.retry_after == RATE_LIMIT_WINDOW == 900.0


def test_a_rate_limit_exceeded_problem_is_a_rate_limit_at_another_status() -> None:
    """NOT RECORDED: the problem ``rate-limit-exceeded`` at HTTP 403, both of which
    ``pages/response-codes-and-errors.md`` lists, neither with the other, in the shape of the
    recorded 401 (conventions §10, kind 2)."""
    error = classify(answer(403, problem("rate-limit-exceeded", 403)))
    assert isinstance(error, RateLimitError)
    assert error.retry_after == RATE_LIMIT_WINDOW


def test_a_rate_limit_exceeded_problem_at_a_5xx_falls_through_to_core() -> None:
    """NOT RECORDED: a rate limit's problem at a 5xx, of no shape X sends, to show that the
    source leaves it to core (conventions §10, kind 5)."""
    assert classify(answer(503, problem("rate-limit-exceeded", 503))) is None


def test_a_usage_cap_waits_the_billing_cycle() -> None:
    """NOT RECORDED: the 429 of a usage cap and its ``usage-capped`` problem, which
    ``pages/response-codes-and-errors.md`` documents, in the shape of the recorded 401
    (conventions §10, kind 2)."""
    error = classify(answer(429, problem("usage-capped", 429), headers={"x-rate-limit-reset": "1"}))
    assert isinstance(error, RateLimitError)
    assert error.retry_after == BILLING_CYCLE == 31 * 86_400
    assert "next billing cycle" in str(error)


def test_a_usage_cap_names_the_task_that_gives_its_day() -> None:
    """The refused answer names no day, so ``retry_after`` stays the longest cycle, and the text
    names the task that gives the day, ``get_usage``, with its tool, and the field, as an error
    that names another task does (conventions §8; https://github.com/xippios/sdk-x/issues/44).

    NOT RECORDED: the 429 of a usage cap and its ``usage-capped`` problem, which
    ``pages/response-codes-and-errors.md`` documents, in the shape of the recorded 401
    (conventions §10, kind 2)."""
    error = classify(answer(429, problem("usage-capped", 429)))
    assert isinstance(error, RateLimitError)
    assert error.retry_after == BILLING_CYCLE
    assert str(error) == (
        "X usage cap reached (HTTP 429 from GET /2/users/by): Usage Capped; A usage-capped "
        "problem. Requests are blocked until the next billing cycle: get_usage() gives the day "
        "of the month on which it starts as cap_reset_day (over MCP, the tool x_get_usage), and "
        "the Developer Console shows the cycle and the spending limit."
    )
    assert "get_usage" in tasks.__all__


def test_a_5xx_falls_through_to_core() -> None:
    """NOT RECORDED: the 503 that ``pages/response-codes-and-errors.md`` documents, ``about:blank``
    its type, in the shape of the recorded 401 (conventions §10, kind 2)."""
    assert classify(answer(503, UNAVAILABLE)) is None


def test_a_body_that_is_not_json_maps_by_status() -> None:
    """NOT RECORDED: a 400 whose body is HTML, of no shape X sends, to show that the status
    alone maps it (conventions §10, kind 5)."""
    response = httpx.Response(400, content=b"<html>bad</html>", request=httpx.Request("GET", URL))
    assert isinstance(classify(response), InvalidRequestError)


# The pace


@pytest.mark.rate_limited
async def test_the_second_of_two_archive_searches_waits_its_second(
    replay_fixture: ReplayFixture,
) -> None:
    """X takes one request of the archive search a second beside its 300 in 15 minutes
    (``pages/rate-limits.md``), and the client's own pace keeps it: two calls, one after the
    other, take a second at least (https://github.com/xippios/sdk-x/issues/39)."""
    route = replay_fixture("search_posts_all", "usda_ten")
    started = time.monotonic()
    await tasks.search_all_posts_async("from:USDA")
    await tasks.search_all_posts_async("from:USDA")
    assert time.monotonic() - started >= 0.99, "a second, less the resolution of the loop's clock"
    assert route.call_count == 2


# One attempt


def test_the_client_makes_one_attempt() -> None:
    """X bills a read, so a request is sent once (sdk-core ADR-0061, decision 10)."""
    assert config.retry.max_attempts == 1


async def test_a_5xx_is_raised_after_one_request(respx_mock: respx.MockRouter) -> None:
    """NOT RECORDED: the 503 that ``pages/response-codes-and-errors.md`` documents, as above
    (conventions §10, kind 2)."""
    route = respx_mock.get("https://api.x.com/2/users/by").mock(
        return_value=httpx.Response(503, json=UNAVAILABLE)
    )
    with pytest.raises(UpstreamError) as raised:
        await client.get_answer("/users/by", params={"usernames": "USDA"})
    assert raised.value.status == 503
    assert route.call_count == 1


async def test_a_429_is_raised_after_one_request_with_the_seconds_to_its_reset(
    respx_mock: respx.MockRouter,
) -> None:
    """A window that resets in five seconds is not waited out either: the caller decides.

    NOT RECORDED: the documented 429 with its ``rate-limit-exceeded`` problem and its header
    ``x-rate-limit-reset``, in the shape of the recorded 401 (conventions §10, kind 2).
    """
    reset = str(int(time.time()) + 5)
    route = respx_mock.get("https://api.x.com/2/users/by").mock(
        return_value=httpx.Response(
            429, json=problem("rate-limit-exceeded", 429), headers={"x-rate-limit-reset": reset}
        )
    )
    with pytest.raises(RateLimitError) as raised:
        await client.get_answer("/users/by", params={"usernames": "USDA"})
    assert route.call_count == 1
    assert raised.value.retry_after is not None
    assert 5 - SLACK <= raised.value.retry_after <= 5 + SLACK
    assert "(HTTP 429 from GET /2/users/by)" in str(raised.value)
