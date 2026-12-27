"""Live smoke tests, one per task, skipped unless XIPPIOS_LIVE_TESTS=1 (conventions §10).

Each test calls its task once, one request, and fails on an empty page. A run on
``workflow_dispatch`` or a local one sends all fourteen and spends X credits, at the prices of
``docs/upstream/pages/pricing.md`` in the snapshot that ``FETCHED.md`` dates, together at most
about 0.190 USD: one user by username (0.010) and one by its id (0.010), five posts of
@XDevelopers' at most (0.025), one post by its id (0.005), a recent search and an archive search
of ten posts at most each (0.050 and 0.050), one full-archive count (0.010), one recent count
(0.005), one List that @XDevelopers owns (0.005), one List by its id (0.005), one post of a List
(0.005), one member of the List, counted as a user (0.010), and the usage and the credit balance
(no price).

The nightly run (``GITHUB_EVENT_NAME`` ``schedule``) sends three requests: the test of one of the
twelve tasks that X bills, ``tonight``'s, whose turn comes by the day's number, so that each of
them runs once in twelve nights, 0.005 to 0.050 USD, and those of the two for which X's pricing
page states no price, ``UNPRICED``; the eleven others skip there (``skip_unless_its_turn``), as
ADR-0001's decision 2 has it since its amendment of 2026-12-04
(https://github.com/xippios/sdk-x/issues/30).
After a run, xippios-core's testing plugin prints the requests it sent in one line, ``requests sent
by the live run: <n>``: in the log of ``live.yml``, that line is the count a release cites
(``/release-prep``). The tests assert shapes and counts, never a payload, which ``--tb=short``
keeps out of a public log only in part.
"""

import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from xippios.x import tasks

pytestmark = [pytest.mark.live, pytest.mark.usefixtures("nightly_turn")]

XDEVELOPERS = "2244994945"
"""@XDevelopers' user id, as ``get_users_by_usernames/three_accounts`` records it."""
USDA = "61853389"
"""@USDA's user id, likewise."""
FAO = "19649135"
"""@FAO's user id, likewise."""
XDEVELOPERS_POST = "2114879022433800258"
"""@XDevelopers' most recent post at recording, as ``get_posts_by_ids/most_recent_three`` records
it."""
LIST_ID = "715919216927322112"
"""A List @XDevelopers owns, the List fixtures' (``scripts/record_fixture.py``, ``LISTS``)."""

UNPRICED = ("get_usage", "get_usage_credits")
"""The tasks whose request X's pricing page states no price for, whose tests the nightly run
sends every night."""
BILLABLE = tuple(task for task in tasks.__all__ if task not in UNPRICED)
"""The tasks whose request X bills, in the order of ``tasks.__all__``: the nightly run sends the
test of one of them a night, in turn."""


def tonight(day: date) -> str:
    """The billable task whose test the nightly run of ``day`` sends, by the day's ordinal number,
    which runs on across a year's end."""
    return BILLABLE[day.toordinal() % len(BILLABLE)]


def skip_unless_its_turn(task: str, day: date) -> None:
    """Skip ``task``'s test in the scheduled run of ``day`` unless X's pricing page states no price
    for it or its turn is ``day``'s; run it otherwise."""
    if os.environ.get("GITHUB_EVENT_NAME") != "schedule":
        return
    if task in UNPRICED or task == tonight(day):
        return
    pytest.skip(
        f"the nightly run spends one billable call, test_{tonight(day)}'s tonight; this test "
        "runs on its own night, on workflow_dispatch and locally"
    )


@pytest.fixture
def nightly_turn(request: pytest.FixtureRequest) -> None:
    """``skip_unless_its_turn`` for the task that the test is named after, on the day in UTC."""
    skip_unless_its_turn(request.node.name.removeprefix("test_"), datetime.now(UTC).date())


def test_get_users() -> None:
    """One user by username, about 0.010 USD."""
    result = tasks.get_users(["XDevelopers"])
    assert result.meta.endpoint == "getUsersByUsernames"
    assert result.data.data is not None
    assert [user.id for user in result.data.data] == [XDEVELOPERS]
    assert result.data.data[0].public_metrics is not None


def test_get_users_by_ids() -> None:
    """One user by its id, about 0.010 USD."""
    result = tasks.get_users_by_ids([XDEVELOPERS])
    assert result.meta.endpoint == "getUsersByIds"
    assert result.data.data is not None
    assert [user.id for user in result.data.data] == [XDEVELOPERS]


def test_get_user_posts() -> None:
    """Five posts of @XDevelopers' at most, X's least page, about 0.025 USD: at least one, each by
    @XDevelopers."""
    result = tasks.get_user_posts(XDEVELOPERS, max_results=5)
    assert result.meta.endpoint == "getUsersPosts"
    assert result.data.meta is not None
    posts = result.data.data or []
    assert 1 <= len(posts) <= 5
    assert all(post.created_at is not None for post in posts)
    assert {post.author_id for post in posts} == {XDEVELOPERS}


def test_get_posts() -> None:
    """One post of @XDevelopers' by its id, about 0.005 USD."""
    result = tasks.get_posts([XDEVELOPERS_POST])
    assert result.meta.endpoint == "getPostsByIds"
    assert [post.id for post in result.data.data or []] == [XDEVELOPERS_POST]


def test_search_recent_posts() -> None:
    """The posts of the last seven days of @USDA, @FAO and @XDevelopers together, ten at most,
    about 0.050 USD: at least one, each by one of the three."""
    result = tasks.search_recent_posts("from:USDA OR from:FAO OR from:XDevelopers")
    assert result.meta.endpoint == "searchPostsRecent"
    assert result.data.meta is not None
    posts = result.data.data or []
    assert 1 <= len(posts) <= 10
    assert {post.author_id for post in posts} <= {USDA, FAO, XDEVELOPERS}


def test_search_all_posts() -> None:
    """@USDA's posts of November 2026, which the recent search no longer reaches, ten at most, about
    0.050 USD: at least one, each by @USDA and of that month."""
    start, end = datetime(2026, 11, 1, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC)
    result = tasks.search_all_posts("from:USDA", start_time=start, end_time=end)
    assert result.meta.endpoint == "searchPostsAll"
    assert result.data.meta is not None
    posts = result.data.data or []
    assert 1 <= len(posts) <= 10
    assert {post.author_id for post in posts} == {USDA}
    assert all(post.created_at is not None and start <= post.created_at <= end for post in posts)


def test_count_posts() -> None:
    """Hourly buckets, upstream's default, about 0.010 USD: none longer than an hour (the newest
    can end early), their sum the page's total."""
    result = tasks.count_posts("from:XDevelopers")
    assert result.meta.endpoint == "getPostsCountsAll"
    assert result.meta.request["granularity"] == "hour"
    buckets = result.data.data
    assert buckets
    assert len(buckets) <= 31 * 24 + 1
    assert all(timedelta(0) < b.end - b.start <= timedelta(hours=1) for b in buckets)
    assert result.data.meta is not None
    assert result.data.meta.total_post_count == sum(b.post_count for b in buckets)


def test_count_recent_posts() -> None:
    """Hourly buckets of the last seven days, upstream's default, about 0.005 USD: none longer
    than an hour, their sum the page's total."""
    result = tasks.count_recent_posts("from:XDevelopers")
    assert result.meta.endpoint == "getPostsCountsRecent"
    assert result.meta.request["granularity"] == "hour"
    buckets = result.data.data
    assert buckets
    assert len(buckets) <= 7 * 24 + 1
    assert all(timedelta(0) < b.end - b.start <= timedelta(hours=1) for b in buckets)
    assert result.data.meta is not None
    assert result.data.meta.total_post_count == sum(b.post_count for b in buckets)


def test_get_user_owned_lists() -> None:
    """One List that @XDevelopers owns, about 0.005 USD."""
    result = tasks.get_user_owned_lists(XDEVELOPERS, max_results=1)
    assert result.meta.endpoint == "getUsersOwnedLists"
    assert len(result.data.data or []) == 1
    assert all(item.name is not None for item in result.data.data or [])


def test_get_list() -> None:
    """One List of @XDevelopers' by its id, about 0.005 USD."""
    result = tasks.get_list(LIST_ID)
    assert result.meta.endpoint == "getListsById"
    assert result.data.data is not None
    assert result.data.data.id == LIST_ID
    assert result.data.data.name is not None


def test_get_list_posts() -> None:
    """One post of the List, about 0.005 USD."""
    result = tasks.get_list_posts(LIST_ID, max_results=1)
    assert result.meta.endpoint == "getListsPosts"
    assert len(result.data.data or []) == 1


def test_get_list_members() -> None:
    """One member of the List, about 0.010 USD, counted as a user."""
    result = tasks.get_list_members(LIST_ID, max_results=1)
    assert result.meta.endpoint == "getListsMembers"
    assert len(result.data.data or []) == 1


def test_get_usage() -> None:
    """The usage of one day, no price stated."""
    result = tasks.get_usage(days=1)
    assert result.meta.endpoint == "getUsage"
    assert result.data.data is not None
    assert result.data.data.cap_reset_day is not None


def test_get_usage_credits() -> None:
    """The balance's shape and no value, no price stated: the log of ``live.yml`` is public."""
    result = tasks.get_usage_credits()
    assert result.meta.endpoint == "getUsageCredits"
    balance = result.data.data
    assert balance is not None
    figures = [balance.total_balance, balance.prepaid_balance, balance.free_balance]
    figures += [grant.amount for grant in balance.free_grants]
    assert all(isinstance(figure, Decimal) for figure in figures)
