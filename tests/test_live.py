"""Live smoke tests, one per task, skipped unless XIPPIOS_LIVE_TESTS=1 (conventions §10).

Each test calls its task once, one request, thirteen requests in a run on ``workflow_dispatch``
or a local one, and spends X credits, at the prices of ``docs/upstream/pages/pricing.md`` in the
snapshot that ``FETCHED.md`` dates. The nightly run (``GITHUB_EVENT_NAME`` ``schedule``) sends one
request, ``test_get_users``' lookup of @XDevelopers, about 0.010 USD
(https://github.com/xippios/sdk-x/pull/1); the other twelve skip there
(``not_in_the_nightly_run``) and run on ``workflow_dispatch`` and locally
(https://github.com/xippios/sdk-x/pull/8), together at most about 0.13 USD: one user by its id
(0.010), five posts of @XDevelopers' (0.025), one post by its id (0.005), a recent search of ten
posts at most (0.050), one full-archive count (0.010), one recent count (0.005), one List that
@XDevelopers owns and one that it follows (0.005 each), one post of a List (0.005), one member of
the List, counted as a user (0.010), the usage and the credit balance (no price). After a run,
xippios-core's
testing plugin prints the requests it sent in one line, ``requests sent by the live run: <n>``:
in the log of ``live.yml``, that line is the count a release cites (``/release-prep``). They
assert shapes and counts, never a payload, which ``--tb=short`` keeps out of a public log only in
part.
"""

import os
from datetime import timedelta
from decimal import Decimal

import pytest

from xippios.x import tasks

pytestmark = pytest.mark.live

XDEVELOPERS = "2244994945"
"""@XDevelopers' user id, as ``get_users_by_usernames/three_accounts`` records it."""
XDEVELOPERS_POST = "2114879022433800258"
"""@XDevelopers' most recent post at recording, as ``get_posts_by_ids/most_recent_three`` records
it."""
LIST_ID = "715919216927322112"
"""A List @XDevelopers owns, the List fixtures' (``scripts/record_fixture.py``, ``LISTS``)."""


def not_in_the_nightly_run() -> None:
    """Skip in the scheduled run, which spends one billable call; run otherwise."""
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        pytest.skip(
            "the nightly run spends one billable call, test_get_users'; this test runs "
            "on workflow_dispatch and locally"
        )


def test_get_users() -> None:
    """The nightly call: one user, about 0.010 USD."""
    result = tasks.get_users(["XDevelopers"])
    assert result.meta.endpoint == "getUsersByUsernames"
    assert result.data.data is not None
    assert [user.id for user in result.data.data] == [XDEVELOPERS]
    assert result.data.data[0].public_metrics is not None


def test_get_users_by_ids() -> None:
    """One user by its id, about 0.010 USD."""
    not_in_the_nightly_run()
    result = tasks.get_users_by_ids([XDEVELOPERS])
    assert result.meta.endpoint == "getUsersByIds"
    assert result.data.data is not None
    assert [user.id for user in result.data.data] == [XDEVELOPERS]


def test_get_user_posts() -> None:
    not_in_the_nightly_run()
    result = tasks.get_user_posts(XDEVELOPERS, max_results=5)
    assert result.meta.endpoint == "getUsersPosts"
    assert result.data.meta is not None
    assert len(result.data.data or []) <= 5
    assert all(post.created_at is not None for post in result.data.data or [])


def test_get_posts() -> None:
    """One post of @XDevelopers' by its id, about 0.005 USD."""
    not_in_the_nightly_run()
    result = tasks.get_posts([XDEVELOPERS_POST])
    assert result.meta.endpoint == "getPostsByIds"
    assert [post.id for post in result.data.data or []] == [XDEVELOPERS_POST]


def test_search_recent_posts() -> None:
    not_in_the_nightly_run()
    result = tasks.search_recent_posts("from:XDevelopers")
    assert result.meta.endpoint == "searchPostsRecent"
    assert result.data.meta is not None
    assert len(result.data.data or []) <= 10


def test_count_posts() -> None:
    """Hourly buckets, upstream's default: none longer than an hour (the newest can end
    early), their sum the page's total."""
    not_in_the_nightly_run()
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
    not_in_the_nightly_run()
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
    not_in_the_nightly_run()
    result = tasks.get_user_owned_lists(XDEVELOPERS, max_results=1)
    assert result.meta.endpoint == "getUsersOwnedLists"
    assert len(result.data.data or []) == 1
    assert all(item.name is not None for item in result.data.data or [])


def test_get_user_followed_lists() -> None:
    """One List that @XDevelopers follows, about 0.005 USD."""
    not_in_the_nightly_run()
    result = tasks.get_user_followed_lists(XDEVELOPERS, max_results=1)
    assert result.meta.endpoint == "getUsersFollowedLists"
    assert len(result.data.data or []) <= 1


def test_get_list_posts() -> None:
    not_in_the_nightly_run()
    result = tasks.get_list_posts(LIST_ID, max_results=1)
    assert result.meta.endpoint == "getListsPosts"
    assert len(result.data.data or []) <= 1


def test_get_list_members() -> None:
    """One member of the List, about 0.010 USD, counted as a user."""
    not_in_the_nightly_run()
    result = tasks.get_list_members(LIST_ID, max_results=1)
    assert result.meta.endpoint == "getListsMembers"
    assert len(result.data.data or []) == 1


def test_get_usage() -> None:
    not_in_the_nightly_run()
    result = tasks.get_usage(days=1)
    assert result.meta.endpoint == "getUsage"
    assert result.data.data is not None
    assert result.data.data.cap_reset_day is not None


def test_get_usage_credits() -> None:
    """The balance's shape and no value: the log of ``live.yml`` is public."""
    not_in_the_nightly_run()
    result = tasks.get_usage_credits()
    assert result.meta.endpoint == "getUsageCredits"
    balance = result.data.data
    assert balance is not None
    figures = [balance.total_balance, balance.prepaid_balance, balance.free_balance]
    figures += [grant.amount for grant in balance.free_grants]
    assert all(isinstance(figure, Decimal) for figure in figures)
