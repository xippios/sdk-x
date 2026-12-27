"""Replay tests on recorded fixtures, at least one per task (conventions §10).

Each task is called through its sync facade and sends exactly the recorded query of the
fixture it replays, which ``sent_query`` compares; the fixtures are the wrappers', recorded
on 2026-10-29, 2026-12-04 and 2026-12-27 from @XDevelopers, @USDA and @FAO and from a List
@XDevelopers owns, their free text rewritten: ``get_users`` replays ``get_users_by_usernames``'
``partial_errors`` and ``nobody`` and, with the expansion ``most_recent_post_id``,
``xdevelopers_post_fields``; ``get_user_posts`` ``get_users_posts/usda_ten``,
``usda_ten_page_2``, ``usda_originals_ten`` and ``unknown_id``; ``get_posts``
``get_posts_by_ids/most_recent_three``; ``search_recent_posts``
``search_posts_recent/usda_ten``, ``usda_ten_page_2``, ``usda_since_by_relevancy``,
``usda_conversation``, ``fao_none`` and ``unbalanced_parenthesis``; ``search_all_posts``
``search_posts_all/usda_ten``, ``usda_ten_page_2``, ``usda_none`` and ``unbalanced_parenthesis``;
``count_posts`` ``get_posts_counts_all/usda_by_day``, ``usda_by_hour``, ``usda_by_hour_page_2``,
``usda_by_minute`` and ``usda_since_newest``; ``count_recent_posts``
``get_posts_counts_recent/usda_by_day``; ``get_list_posts``
``get_lists_posts/xdevelopers_list_ten`` and ``unknown_id``;
``get_list_members`` ``get_lists_members/xdevelopers_list_ten`` and ``unknown_id``; ``get_usage``
``get_usage/seven_days``; ``get_users_by_ids`` ``get_users_by_ids/three_accounts``;
``get_user_owned_lists`` ``get_users_owned_lists/xdevelopers_ten`` and ``unknown_id``;
``get_list`` ``get_lists_by_id/xdevelopers_list`` and ``unknown_id``;
``get_usage_credits`` ``get_usage_credits/balance``, its figures the recorder's invented ones.
Answers no recording gave are built in memory from recorded ones,
each with its kind of conventions §10: for the MCP result caps pages of 100 posts, with texts
of 302 Latin characters and the longest fields the tasks ask for, and with texts of 280
characters of three bytes, with and without a problem in ``errors``, lookups of 100 users, a
page of 100 members, a page of 100 Lists, and 930 count buckets; and X's documented answer for a
user or a List that it withholds from the key, composed in the shape of a recorded one.

Before them stands the order of the arguments, after them the time in each task's ``meta`` and
the adapters: the MCP server through core's in-process client (its text, the price in each
tool's description, its default page against the OpenAPI document's, its caps, a whole page and a
cut one, the error answers) and the HTTP router (an answer, a refusal as a problem); then the live
tests' nightly rule. Beside the tests of a List's members stand those of what the tools'
descriptions say of a List that X lacks, and of what they, the README and the docstring of
``tasks.py`` say of one that X withholds. That the adapters serve the fourteen tasks is the family
check's (``tests/test_family.py``).
"""

import dataclasses
import importlib.util
import inspect
import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
import respx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mcp.client import Client
from xippios.core import Answer, AuthError, InvalidRequestError, NotFoundError, Result, ResultMeta
from xippios.core.testing import (
    ReplayFixture,
    assert_time_between,
    fixture_path,
    load_fixture,
    mcp_call,
    mcp_call_text,
    recorded_query,
    sent_query,
)

import xippios.x
from xippios.x import api, tasks
from xippios.x._client import client
from xippios.x.http import router
from xippios.x.mcp import server
from xippios.x.models import (
    Exclude,
    GetPostsCountsAllResponse,
    GetUsersPostsResponse,
    Granularity,
    ListField,
    SearchPostsAllResponse,
    SearchPostsRecentResponse,
    SortOrder,
    UserExpansion,
)

FIXTURES = Path(__file__).parent / "fixtures"
TEXT = "[text rewritten]"
POST_FIELDS = [field.value for field in tasks.POST_FIELDS]
USER_FIELDS = [field.value for field in tasks.USER_FIELDS]
MEMBER_FIELDS = [field.value for field in tasks.MEMBER_FIELDS]
LIST_FIELDS = [field.value for field in tasks.LIST_FIELDS]
USAGE_FIELDS = [field.value for field in tasks.USAGE_FIELDS]
"""The field sets of the tasks, as ``meta.request`` writes them. The recorded queries hold their
values: each task's replay compares what it sends with what was recorded."""
USDA = "61853389"
XDEVELOPERS = "2244994945"
FAO = "19649135"
UNKNOWN = "9000000000000000000"
LIST_ID = "715919216927322112"
CONVERSATION = "2128575426490441855"
"""@USDA's most recent post on 2026-12-04, the post that started the recorded conversation."""
POSTS = ["2114879022433800258", "2115806101480337475", "2115789000682180921"]
"""The most recent posts of @XDevelopers, @USDA and @FAO at recording, as
``get_users_by_usernames/three_accounts`` gives them, in the order of ``most_recent_three``."""


def recorded(wrapper: str, case: str) -> dict[str, str]:
    return recorded_query(load_fixture(fixture_path(FIXTURES, wrapper, case)))


def body(wrapper: str, case: str) -> Any:
    return json.loads(load_fixture(fixture_path(FIXTURES, wrapper, case)).response.body)


def assert_meta(meta: ResultMeta, endpoint: str, before: datetime, after: datetime) -> None:
    """What every task's meta holds: the slug, the operation, now; no release time, no
    vintage, no total (X states no release time for a page)."""
    assert meta.source == "x"
    assert meta.endpoint == endpoint
    assert_time_between(meta.retrieved_at, before, after)
    assert meta.published_at is None
    assert meta.published_at_naive is False
    assert meta.vintage is None
    assert meta.total is None


def call[T](task: Callable[[], Result[T]]) -> tuple[Result[T], datetime, datetime]:
    """The task's result with the clock read before and after the call."""
    before = datetime.now(UTC)
    result = task()
    return result, before, datetime.now(UTC)


# The arguments


IDS = ["since_id", "until_id"]
SIGNATURES = {
    "get_users": (["usernames"], ["expansions"]),
    "get_users_by_ids": (["ids"], ["expansions"]),
    "get_user_posts": (
        ["id"],
        ["max_results", "pagination_token", "start_time", "end_time", *IDS, "exclude"],
    ),
    "get_posts": (["ids"], []),
    "search_recent_posts": (
        ["query"],
        ["max_results", "next_token", "start_time", "end_time", *IDS, "sort_order"],
    ),
    "search_all_posts": (
        ["query"],
        ["max_results", "next_token", "start_time", "end_time", *IDS, "sort_order"],
    ),
    "count_posts": (["query"], ["granularity", "next_token", "start_time", "end_time", *IDS]),
    "count_recent_posts": (
        ["query"],
        ["granularity", "next_token", "start_time", "end_time", *IDS],
    ),
    "get_user_owned_lists": (["id"], ["max_results", "pagination_token"]),
    "get_list": (["id"], []),
    "get_list_posts": (["id"], ["max_results", "pagination_token"]),
    "get_list_members": (["id"], ["max_results", "pagination_token"]),
    "get_usage": ([], ["days"]),
    "get_usage_credits": ([], []),
}
"""The positional and the keyword-only arguments of each task, in their order."""


def test_what_identifies_the_answer_is_positional_and_the_rest_keyword_only() -> None:
    """One order in every task: what identifies the answer first and by position, then the
    others by name, the paging token before the times (sdk-core ADR-0061, decision 5), and the
    ids, the posts left out and the order after the times, under X's names
    (https://github.com/xippios/sdk-x/issues/25)."""
    taken = {}
    for name in tasks.__all__:
        parameters = inspect.signature(getattr(tasks, name)).parameters.values()
        taken[name] = (
            [p.name for p in parameters if p.kind is p.POSITIONAL_OR_KEYWORD],
            [p.name for p in parameters if p.kind is p.KEYWORD_ONLY],
        )
    assert taken == SIGNATURES


@pytest.mark.parametrize("name", tasks.__all__)
def test_an_optional_argument_by_position_is_refused(
    respx_mock: respx.MockRouter, name: str
) -> None:
    """The sync facade refuses one argument more than the task takes by position."""
    positional, _ = SIGNATURES[name]
    with pytest.raises(TypeError, match="positional argument"):
        getattr(tasks, name)(*positional, "one more")
    assert not respx_mock.calls


# get_users


def test_get_users_returns_the_found_and_the_problems(replay_fixture: ReplayFixture) -> None:
    """A username X does not find is a problem beside the users found, as X sends it."""
    route = replay_fixture("get_users_by_usernames", "partial_errors")
    result, before, after = call(lambda: tasks.get_users(["XDevelopers", "xippiosnouser01"]))
    assert sent_query(route) == recorded("get_users_by_usernames", "partial_errors")
    assert_meta(result.meta, "getUsersByUsernames", before, after)
    assert result.meta.request == {
        "usernames": ["XDevelopers", "xippiosnouser01"],
        "user.fields": USER_FIELDS,
    }
    page = result.data
    assert page.data is not None
    (user,) = page.data
    assert (user.id, user.username, user.verified_type) == ("2244994945", "XDevelopers", "business")
    assert user.public_metrics is not None
    assert user.public_metrics.post_count == 4381
    assert page.errors is not None
    (problem,) = page.errors
    assert problem.resource_id == "xippiosnouser01"
    assert problem.type.endswith("/resource-not-found")
    assert page.includes is None


def test_get_users_with_the_most_recent_post(replay_fixture: ReplayFixture) -> None:
    """The expansion goes out with ``POST_FIELDS``, which X answers in the document's names."""
    route = replay_fixture("get_users_by_usernames", "xdevelopers_post_fields")
    result, before, after = call(
        lambda: tasks.get_users(["XDevelopers"], expansions=["most_recent_post_id"])
    )
    assert sent_query(route) == recorded("get_users_by_usernames", "xdevelopers_post_fields")
    assert_meta(result.meta, "getUsersByUsernames", before, after)
    assert result.meta.request == {
        "usernames": ["XDevelopers"],
        "user.fields": USER_FIELDS,
        "expansions": ["most_recent_post_id"],
        "post.fields": POST_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert page.includes is not None
    assert page.includes.posts is not None
    (post,) = page.includes.posts
    assert post.id == page.data[0].most_recent_post_id == "2128640866881318977"
    assert post.created_at is not None
    assert (post.author_id, post.in_reply_to_user_id) == ("2244994945", "1716450569358098432")


def test_get_users_finding_nobody_returns_the_page(replay_fixture: ReplayFixture) -> None:
    """No username found: X's HTTP 200 without ``data``, its ``errors`` naming each, as the
    page does where X found some."""
    route = replay_fixture("get_users_by_usernames", "nobody")
    page = tasks.get_users(["xippiosnouser01"]).data
    assert sent_query(route) == recorded("get_users_by_usernames", "nobody")
    assert page.data is None
    assert page.errors is not None
    assert [problem.resource_id for problem in page.errors] == ["xippiosnouser01"]


def test_get_users_refuses_before_the_call(respx_mock: respx.MockRouter) -> None:
    for usernames in ([], ["@USDA"], [f"user{n}" for n in range(101)]):
        with pytest.raises(InvalidRequestError):
            tasks.get_users(usernames)
    assert not respx_mock.calls


@pytest.mark.parametrize(
    ("expansions", "problem"),
    [
        (["pinned_post_id"], "expansions: 'pinned_post_id' is not one of most_recent_post_id"),
        (["affiliation"], "expansions: 'affiliation' is not one of most_recent_post_id"),
        (["most_recent_post_id"] * 2, "expansions: 'most_recent_post_id' is given twice"),
        ([], "expansions takes at least one value"),
        (
            "most_recent_post_id",
            "expansions is a list of values, e.g. ['most_recent_post_id'], not one string",
        ),
    ],
)
def test_get_users_takes_one_expansion(
    respx_mock: respx.MockRouter, expansions: Any, problem: str
) -> None:
    """X's two other values bring billed objects that no recording holds, so they stay out of
    reach (https://github.com/xippios/sdk-x/issues/62), refused before the call."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_users(["XDevelopers"], expansions=expansions)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


@pytest.mark.anyio
@pytest.mark.parametrize("name", ["x_get_users", "x_get_users_by_ids"])
async def test_the_tool_names_the_expansion_it_takes(name: str) -> None:
    """The schema that an agent reads holds the served value and no other of X's three, and
    the value is one of the document's (sdk-core ADR-0061, decision 12)."""
    (tool,) = [tool for tool in await server.list_tools() if tool.name == name]
    (values, nothing) = tool.input_schema["properties"]["expansions"]["anyOf"]
    assert values["items"]["const"] == UserExpansion.MOST_RECENT_POST_ID
    assert nothing == {"type": "null"}


# get_users_by_ids


def test_get_users_by_ids(replay_fixture: ReplayFixture) -> None:
    """The three accounts by id, as ``get_users`` reads them by username: the users in the order
    of the ids, with the tasks' user fields (https://github.com/xippios/sdk-x/issues/79)."""
    route = replay_fixture("get_users_by_ids", "three_accounts")
    result, before, after = call(lambda: tasks.get_users_by_ids([XDEVELOPERS, USDA, FAO]))
    assert sent_query(route) == recorded("get_users_by_ids", "three_accounts")
    assert_meta(result.meta, "getUsersByIds", before, after)
    assert result.meta.request == {"ids": [XDEVELOPERS, USDA, FAO], "user.fields": USER_FIELDS}
    page = result.data
    assert page.data is not None
    assert [(user.id, user.username) for user in page.data] == [
        (XDEVELOPERS, "XDevelopers"),
        (USDA, "USDA"),
        (FAO, "FAO"),
    ]
    assert page.errors is None
    assert page.includes is None


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ({"ids": []}, "ids takes 1 to 100 values, not 0"),
        ({"ids": ["USDA"]}, "ids: 'USDA' does not match [0-9]{1,19}"),
        ({"ids": [str(n) for n in range(101)]}, "ids takes 1 to 100 values, not 101"),
        ({"ids": "61853389"}, "ids is a list of values, e.g. ['61853389'], not one string"),
        (
            {"ids": [USDA], "expansions": ["pinned_post_id"]},
            "expansions: 'pinned_post_id' is not one of most_recent_post_id",
        ),
        (
            {"ids": [USDA], "expansions": ["affiliation"]},
            "expansions: 'affiliation' is not one of most_recent_post_id",
        ),
    ],
)
def test_get_users_by_ids_refuses_before_the_call(
    respx_mock: respx.MockRouter, arguments: dict[str, Any], problem: str
) -> None:
    """The ids as the document bounds them, and the one expansion that ``get_users`` takes too
    (https://github.com/xippios/sdk-x/issues/79)."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_users_by_ids(**arguments)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


# get_user_posts


def test_get_user_posts(replay_fixture: ReplayFixture) -> None:
    """One page of @USDA's posts, newest first, each with its own ``created_at``, its author
    and what it references, a repost by X's own type ``reposted``
    (https://github.com/xippios/sdk-x/issues/95); seven where ten were asked for, with the token
    of the next page, which X's guides allow (``pages/pagination.md``, "Notes")."""
    route = replay_fixture("get_users_posts", "usda_ten")
    result, before, after = call(lambda: tasks.get_user_posts(USDA))
    assert sent_query(route) == recorded("get_users_posts", "usda_ten")
    assert_meta(result.meta, "getUsersPosts", before, after)
    assert result.meta.request == {"id": USDA, "max_results": 10, "post.fields": POST_FIELDS}
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 7
    assert page.data[0].created_at == datetime(2026, 12, 3, 19, 41, 43, tzinfo=UTC)
    assert {post.text for post in page.data} == {TEXT}
    assert {post.author_id for post in page.data} == {USDA}
    assert page.data[1].referenced_posts is not None
    assert [ref.type for ref in page.data[1].referenced_posts] == ["reposted"]
    assert page.meta.next_token


def test_the_post_tasks_name_the_type_of_a_repost() -> None:
    """An agent reads a tool's description, so each task that returns posts names the type that
    X gives a repost, which the document does not list
    (https://github.com/xippios/sdk-x/issues/95)."""
    for task in (
        tasks.get_user_posts,
        tasks.get_posts,
        tasks.search_recent_posts,
        tasks.search_all_posts,
        tasks.get_list_posts,
    ):
        assert "``reposted``" in (task.__doc__ or ""), task.__name__


def test_get_user_posts_sends_the_token_and_the_times(replay_fixture: ReplayFixture) -> None:
    """The paging token and the times go out as the wrapper sends them, and ``meta.request``
    keeps the token as sent: X's cursors are data (``_client.py``).

    The answer is the recorded second page, which was asked for without times, and the test
    asserts what was sent alone (conventions §10, kind 3)."""
    route = replay_fixture("get_users_posts", "usda_ten_page_2")
    token = GetUsersPostsResponse.model_validate(body("get_users_posts", "usda_ten")).meta
    assert token is not None
    assert token.next_token is not None
    result = tasks.get_user_posts(
        USDA,
        max_results=100,
        pagination_token=token.next_token,
        start_time=datetime(2026, 10, 1, tzinfo=UTC),
        end_time=datetime(2026, 10, 29, tzinfo=UTC),
    )
    assert sent_query(route) == {
        "max_results": "100",
        "pagination_token": token.next_token,
        "start_time": "2026-10-01T00:00:00Z",
        "end_time": "2026-10-29T00:00:00Z",
        "post.fields": ",".join(POST_FIELDS),
    }
    assert result.meta.request["pagination_token"] == token.next_token
    assert result.meta.request["start_time"] == "2026-10-01T00:00:00Z"


def test_get_user_posts_without_replies_and_reposts(replay_fixture: ReplayFixture) -> None:
    """``exclude`` with both values replays a recorded page of @USDA's own posts: seven where
    ten were asked for, none a reply and none referencing another post, and ``meta.request``
    holds ``exclude`` (https://github.com/xippios/sdk-x/issues/25)."""
    route = replay_fixture("get_users_posts", "usda_originals_ten")
    result, before, after = call(
        lambda: tasks.get_user_posts(USDA, exclude=[Exclude.REPLIES, Exclude.RETWEETS])
    )
    assert sent_query(route) == recorded("get_users_posts", "usda_originals_ten")
    assert_meta(result.meta, "getUsersPosts", before, after)
    assert result.meta.request == {
        "id": USDA,
        "max_results": 10,
        "exclude": ["replies", "retweets"],
        "post.fields": POST_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 7
    assert {post.author_id for post in page.data} == {USDA}
    assert all(post.in_reply_to_user_id is None for post in page.data)
    assert all(post.referenced_posts is None for post in page.data)
    assert page.meta.next_token


def test_get_user_posts_sends_the_ids_and_the_posts_left_out(
    replay_fixture: ReplayFixture,
) -> None:
    """``since_id``, ``until_id`` and ``exclude`` go out under X's names, and ``meta.request``
    holds each (https://github.com/xippios/sdk-x/issues/25). ``since_id`` beside
    ``start_time`` goes out too: the document forbids the two together for the search alone.

    The answer is the recorded first page, which was asked for without them, and the test
    asserts what was sent alone (conventions §10, kind 3)."""
    route = replay_fixture("get_users_posts", "usda_ten")
    result = tasks.get_user_posts(
        USDA,
        start_time=datetime(2026, 12, 1, tzinfo=UTC),
        since_id="2127441407615058272",
        until_id="2128575426490441855",
        exclude=[Exclude.REPLIES, Exclude.RETWEETS],
    )
    assert sent_query(route) == {
        "max_results": "10",
        "start_time": "2026-12-01T00:00:00Z",
        "since_id": "2127441407615058272",
        "until_id": "2128575426490441855",
        "exclude": "replies,retweets",
        "post.fields": ",".join(POST_FIELDS),
    }
    assert result.meta.request == {
        "id": USDA,
        "max_results": 10,
        "start_time": "2026-12-01T00:00:00Z",
        "since_id": "2127441407615058272",
        "until_id": "2128575426490441855",
        "exclude": ["replies", "retweets"],
        "post.fields": POST_FIELDS,
    }


@pytest.mark.parametrize(("since_id", "until_id"), [("5", "5"), ("10", "9")])
def test_get_user_posts_refuses_a_since_id_not_below_until_id(
    respx_mock: respx.MockRouter, since_id: str, until_id: str
) -> None:
    """The OpenAPI document's ``getUsersPosts`` says "When both are provided, ``since_id`` must
    be less than ``until_id``": compared as numbers, refused before the call."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_user_posts(USDA, since_id=since_id, until_id=until_id)
    assert str(raised.value) == (
        f"since_id must be less than until_id: {since_id!r} is not less than {until_id!r}. "
        "Nothing was sent."
    )
    assert not respx_mock.calls


@pytest.mark.parametrize(
    ("exclude", "problem"),
    [
        (["quotes"], "exclude: 'quotes' is not one of replies, retweets"),
        (["replies", "replies"], "exclude: 'replies' is given twice"),
        ([], "exclude takes at least one value"),
        ("replies", "exclude is a list of values, e.g. ['replies'], not one string"),
    ],
)
def test_get_user_posts_refuses_what_exclude_does_not_take(
    respx_mock: respx.MockRouter, exclude: Any, problem: str
) -> None:
    """The document's ``exclude`` takes ``replies`` and ``retweets``, at least one and none
    twice, refused before the call."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_user_posts(USDA, exclude=exclude)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


def test_get_user_posts_second_page(replay_fixture: ReplayFixture) -> None:
    """The first page's ``next_token`` leads to the ten posts before, and the second page
    names the way back in ``previous_token``."""
    first = GetUsersPostsResponse.model_validate(body("get_users_posts", "usda_ten"))
    assert first.meta is not None
    assert first.meta.next_token is not None
    assert first.meta.oldest_id is not None
    route = replay_fixture("get_users_posts", "usda_ten_page_2")
    result = tasks.get_user_posts(USDA, pagination_token=first.meta.next_token)
    assert sent_query(route) == recorded("get_users_posts", "usda_ten_page_2")
    assert result.meta.request["pagination_token"] == first.meta.next_token
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 10
    assert all(int(post.id) < int(first.meta.oldest_id) for post in page.data)
    assert page.meta.previous_token


def test_get_user_posts_unknown_id_is_not_found(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 200 without ``data`` and with a not-found problem: ``NotFoundError``."""
    route = replay_fixture("get_users_posts", "unknown_id")
    with pytest.raises(NotFoundError, match=r"Could not find user with id") as raised:
        tasks.get_user_posts("9000000000000000000")
    assert str(raised.value).startswith(
        "X found nothing (HTTP 200 from GET /2/users/9000000000000000000/tweets): "
    )
    assert sent_query(route) == recorded("get_users_posts", "unknown_id")


def withheld(resource_type: str) -> dict[str, Any]:
    """A page without ``data`` whose one problem is X's for content that it withholds, of
    ``UNKNOWN``, an id that names nobody, so that no account is named.

    NOT RECORDED: a problem of the OpenAPI document's ``NotAuthorizedForResourceProblem``, the
    type that ``docs/upstream/pages/response-codes-and-errors.md`` documents for "private/protected
    content", composed in the shape of X's recorded answer for an unknown id, a 200 without
    ``data`` (``get_users_posts/unknown_id``), its title and detail the test's own (conventions
    §10, kind 2).
    """
    return {
        "errors": [
            {
                "detail": f"Not authorized to see the {resource_type} with id: [{UNKNOWN}].",
                "parameter": "id",
                "resource_id": UNKNOWN,
                "resource_type": resource_type,
                "title": "Authorization Error",
                "type": "https://api.x.com/2/problems/not-authorized-for-resource",
                "value": UNKNOWN,
            }
        ]
    }


def test_get_user_posts_of_a_withheld_user_is_an_auth_error(
    respx_mock: respx.MockRouter,
) -> None:
    """X's documented answer for a protected user's posts raises ``AuthError`` with X's words and
    the status that X sent, where 0.3.0 returned the page (https://github.com/xippios/sdk-x/issues/32).

    NOT RECORDED: ``withheld``, served at the path of a user's posts (conventions §10, kind 2).
    """
    route = respx_mock.get(f"https://api.x.com/2/users/{UNKNOWN}/tweets").mock(
        return_value=httpx.Response(200, json=withheld("user"))
    )
    with pytest.raises(AuthError) as raised:
        tasks.get_user_posts(UNKNOWN)
    assert str(raised.value) == (
        f"X refused access (HTTP 200 from GET /2/users/{UNKNOWN}/tweets): "
        f"Not authorized to see the user with id: [{UNKNOWN}]."
    )
    assert raised.value.status == 200
    assert route.call_count == 1


def test_a_page_with_posts_and_a_withheld_problem_is_returned(
    respx_mock: respx.MockRouter,
) -> None:
    """A page with ``data`` is the page, whatever problems stand beside it ("Partial errors").

    NOT RECORDED: ``get_users_posts/usda_ten`` with ``withheld``'s problem beside its posts
    (conventions §10, kind 4).
    """
    answer = {**body("get_users_posts", "usda_ten"), **withheld("user")}
    respx_mock.get(f"https://api.x.com/2/users/{USDA}/tweets").mock(
        return_value=httpx.Response(200, json=answer)
    )
    page = tasks.get_user_posts(USDA).data
    assert page.data is not None
    assert [post.id for post in page.data] == [post["id"] for post in answer["data"]]
    assert page.errors is not None
    assert len(page.errors) == 1


# get_posts


def test_get_posts(replay_fixture: ReplayFixture) -> None:
    """Three posts by id, one of each recorded account, with the fields that every task that
    returns posts asks for (https://github.com/xippios/sdk-x/issues/21)."""
    route = replay_fixture("get_posts_by_ids", "most_recent_three")
    result, before, after = call(lambda: tasks.get_posts(POSTS))
    assert sent_query(route) == recorded("get_posts_by_ids", "most_recent_three")
    assert_meta(result.meta, "getPostsByIds", before, after)
    assert result.meta.request == {"ids": POSTS, "post.fields": POST_FIELDS}
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert [post.id for post in page.data] == POSTS
    assert page.meta.result_count == 3
    assert {post.text for post in page.data} == {TEXT}
    assert page.data[0].created_at == datetime(2026, 10, 27, 0, 37, 6, tzinfo=UTC)
    assert [post.author_id for post in page.data] == ["2244994945", USDA, "19649135"]
    assert page.errors is None


@pytest.mark.parametrize(
    ("ids", "problem"),
    [
        ([], "ids takes 1 to 100 values, not 0"),
        ([str(n) for n in range(101)], "ids takes 1 to 100 values, not 101"),
        (["@USDA"], "ids: '@USDA' does not match [0-9]{1,19}"),
        (POSTS[0], f"ids is a list of values, e.g. [{POSTS[0]!r}], not one string"),
    ],
)
def test_get_posts_refuses_before_the_call(
    respx_mock: respx.MockRouter, ids: Any, problem: str
) -> None:
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_posts(ids)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


# search_recent_posts


def test_search_recent_posts(replay_fixture: ReplayFixture) -> None:
    route = replay_fixture("search_posts_recent", "usda_ten")
    result, before, after = call(lambda: tasks.search_recent_posts("from:USDA"))
    assert sent_query(route) == recorded("search_posts_recent", "usda_ten")
    assert_meta(result.meta, "searchPostsRecent", before, after)
    assert result.meta.request == {
        "query": "from:USDA",
        "max_results": 10,
        "post.fields": POST_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert len(page.data) == 10
    assert page.data[0].created_at == datetime(2026, 12, 3, 19, 41, 43, tzinfo=UTC)


def test_search_recent_posts_second_page(replay_fixture: ReplayFixture) -> None:
    """The first page's ``next_token`` leads to the ten posts before; it goes out and stays
    in ``meta.request`` as sent."""
    first = SearchPostsRecentResponse.model_validate(body("search_posts_recent", "usda_ten"))
    assert first.meta is not None
    assert first.meta.next_token is not None
    assert first.meta.oldest_id is not None
    route = replay_fixture("search_posts_recent", "usda_ten_page_2")
    result = tasks.search_recent_posts("from:USDA", next_token=first.meta.next_token)
    assert sent_query(route) == recorded("search_posts_recent", "usda_ten_page_2")
    assert result.meta.request["next_token"] == first.meta.next_token
    assert result.data.data is not None
    assert all(int(post.id) < int(first.meta.oldest_id) for post in result.data.data)


def test_search_recent_posts_without_a_match_is_an_empty_page(
    replay_fixture: ReplayFixture,
) -> None:
    """A second in which @FAO posted nothing: X's HTTP 200 with a count of 0 and no ``data``,
    no error."""
    route = replay_fixture("search_posts_recent", "fao_none")
    result = tasks.search_recent_posts(
        "from:FAO -is:retweet -is:reply",
        start_time=datetime(2026, 12, 2, 11, 18, tzinfo=UTC),
        end_time=datetime(2026, 12, 2, 11, 18, 1, tzinfo=UTC),
    )
    assert sent_query(route) == recorded("search_posts_recent", "fao_none")
    page = result.data
    assert page.data is None
    assert page.meta is not None
    assert page.meta.result_count == 0
    assert page.meta.next_token is None


def test_search_recent_posts_since_the_newest_post(replay_fixture: ReplayFixture) -> None:
    """The newest post of a page read before as ``since_id``, ordered by relevancy: nothing came
    after it, an empty page, and ``meta.request`` holds the id and the order
    (https://github.com/xippios/sdk-x/issues/25)."""
    first = SearchPostsRecentResponse.model_validate(body("search_posts_recent", "usda_ten"))
    assert first.meta is not None
    assert first.meta.newest_id is not None
    route = replay_fixture("search_posts_recent", "usda_since_by_relevancy")
    result = tasks.search_recent_posts(
        "from:USDA", since_id=first.meta.newest_id, sort_order=SortOrder.RELEVANCY
    )
    assert sent_query(route) == recorded("search_posts_recent", "usda_since_by_relevancy")
    assert result.meta.request == {
        "query": "from:USDA",
        "max_results": 10,
        "since_id": first.meta.newest_id,
        "sort_order": "relevancy",
        "post.fields": POST_FIELDS,
    }
    assert result.data.data is None
    assert result.data.meta is not None
    assert result.data.meta.result_count == 0


def test_search_recent_posts_sends_the_ids_and_the_order(replay_fixture: ReplayFixture) -> None:
    """``since_id``, ``until_id`` and ``sort_order`` go out under X's names, and
    ``meta.request`` holds each (https://github.com/xippios/sdk-x/issues/25).

    The answer is the recorded first page, which was asked for without them, and the test
    asserts what was sent alone (conventions §10, kind 3)."""
    route = replay_fixture("search_posts_recent", "usda_ten")
    result = tasks.search_recent_posts(
        "from:USDA",
        since_id="2127441407615058272",
        until_id="2128575426490441855",
        sort_order=SortOrder.RELEVANCY,
    )
    sent = {
        "query": "from:USDA",
        "max_results": "10",
        "since_id": "2127441407615058272",
        "until_id": "2128575426490441855",
        "sort_order": "relevancy",
        "post.fields": ",".join(POST_FIELDS),
    }
    assert sent_query(route) == sent
    assert result.meta.request == {
        **sent,
        "max_results": 10,
        "post.fields": POST_FIELDS,
    }


@pytest.mark.parametrize(
    ("given", "problem"),
    [
        (
            {"start_time": datetime(2026, 12, 1, tzinfo=UTC), "since_id": "2127441407615058272"},
            "give start_time or since_id, not both",
        ),
        (
            {"end_time": datetime(2026, 12, 3, tzinfo=UTC), "until_id": "2128575426490441855"},
            "give end_time or until_id, not both",
        ),
    ],
)
def test_search_recent_posts_refuses_an_id_beside_its_time(
    respx_mock: respx.MockRouter, given: dict[str, Any], problem: str
) -> None:
    """The OpenAPI document's ``searchPostsRecent`` says "At most one of ``start_time``,
    ``since_id`` may be provided", and likewise of ``end_time`` and ``until_id``: refused before
    the call."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.search_recent_posts("from:USDA", **given)
    assert str(raised.value) == f"{problem}: at most one may be provided. Nothing was sent."
    assert not respx_mock.calls


def test_search_recent_posts_refuses_a_long_query(respx_mock: respx.MockRouter) -> None:
    """512 characters at most (``pages/rate-limits.md``), refused before the call."""
    with pytest.raises(InvalidRequestError, match="at most 512 characters"):
        tasks.search_recent_posts("from:USDA " + "x" * 503)
    assert not respx_mock.calls


def test_search_recent_posts_refused_query(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 400 with its parser's words, recorded without ``max_results`` and the post
    fields: X refuses a query that it cannot parse whatever else the request asks for
    (conventions §10, kind 3)."""
    replay_fixture("search_posts_recent", "unbalanced_parenthesis")
    with pytest.raises(InvalidRequestError, match="mismatched input"):
        tasks.search_recent_posts("(from:USDA", max_results=10)


def test_search_recent_posts_of_a_conversation(replay_fixture: ReplayFixture) -> None:
    """``conversation_id:<id>``, the query that the docstring shows, finds the post that
    started the conversation and its replies, every one with its ``conversation_id``, and each
    reply names the user it answers and the post it replies to."""
    assert "conversation_id:" in (tasks.search_recent_posts.__doc__ or "")
    route = replay_fixture("search_posts_recent", "usda_conversation")
    query = f"conversation_id:{CONVERSATION}"
    result, before, after = call(lambda: tasks.search_recent_posts(query))
    assert sent_query(route) == recorded("search_posts_recent", "usda_conversation")
    assert_meta(result.meta, "searchPostsRecent", before, after)
    assert result.meta.request == {
        "query": query,
        "max_results": 10,
        "post.fields": POST_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert {post.conversation_id for post in page.data} == {CONVERSATION}
    assert all(post.author_id for post in page.data)
    assert page.data[-1].id == CONVERSATION
    assert page.data[-1].author_id == USDA
    assert page.data[-1].in_reply_to_user_id is None
    for reply in page.data[:-1]:
        assert reply.in_reply_to_user_id is not None
        assert reply.referenced_posts is not None
        assert "replied_to" in {ref.type for ref in reply.referenced_posts}


# search_all_posts


def test_search_all_posts(replay_fixture: ReplayFixture) -> None:
    """One page of the archive, newest first, ten posts asked for where none are named
    (https://github.com/xippios/sdk-x/issues/39)."""
    route = replay_fixture("search_posts_all", "usda_ten")
    result, before, after = call(lambda: tasks.search_all_posts("from:USDA"))
    assert sent_query(route) == recorded("search_posts_all", "usda_ten")
    assert_meta(result.meta, "searchPostsAll", before, after)
    assert result.meta.request == {
        "query": "from:USDA",
        "max_results": 10,
        "post.fields": POST_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert len(page.data) == 10
    assert page.data[0].created_at == datetime(2026, 12, 25, 17, 1, 51, tzinfo=UTC)
    assert {post.author_id for post in page.data} == {USDA}


def test_search_all_posts_second_page(replay_fixture: ReplayFixture) -> None:
    """The first page's ``next_token`` leads to the ten posts before; it goes out and stays
    in ``meta.request`` as sent."""
    first = SearchPostsAllResponse.model_validate(body("search_posts_all", "usda_ten"))
    assert first.meta is not None
    assert first.meta.next_token is not None
    assert first.meta.oldest_id is not None
    route = replay_fixture("search_posts_all", "usda_ten_page_2")
    result = tasks.search_all_posts("from:USDA", next_token=first.meta.next_token)
    assert sent_query(route) == recorded("search_posts_all", "usda_ten_page_2")
    assert result.meta.request["next_token"] == first.meta.next_token
    assert result.data.data is not None
    assert all(int(post.id) < int(first.meta.oldest_id) for post in result.data.data)


def test_search_all_posts_without_a_match_is_an_empty_page(replay_fixture: ReplayFixture) -> None:
    """Two days on which @USDA posted nothing: X's HTTP 200 with a count of 0 and no ``data``,
    no error, and ``meta.request`` holds the times as sent."""
    route = replay_fixture("search_posts_all", "usda_none")
    result = tasks.search_all_posts(
        "from:USDA",
        start_time=datetime(2026, 10, 3, tzinfo=UTC),
        end_time=datetime(2026, 10, 5, tzinfo=UTC),
    )
    assert sent_query(route) == recorded("search_posts_all", "usda_none")
    assert result.meta.request["start_time"] == "2026-10-03T00:00:00Z"
    assert result.meta.request["end_time"] == "2026-10-05T00:00:00Z"
    page = result.data
    assert page.data is None
    assert page.meta is not None
    assert (page.meta.result_count, page.meta.next_token) == (0, None)


def test_search_all_posts_sends_the_page_size_the_ids_and_the_order(
    replay_fixture: ReplayFixture,
) -> None:
    """``max_results`` up to 100, ``since_id``, ``until_id`` and ``sort_order`` go out under X's
    names, and ``meta.request`` holds each.

    The answer is the recorded first page, which was asked for without them, and the test
    asserts what was sent alone (conventions §10, kind 3)."""
    route = replay_fixture("search_posts_all", "usda_ten")
    result = tasks.search_all_posts(
        "from:USDA",
        max_results=100,
        since_id="2127441407615058272",
        until_id="2128575426490441855",
        sort_order=SortOrder.RELEVANCY,
    )
    sent = {
        "query": "from:USDA",
        "max_results": "100",
        "since_id": "2127441407615058272",
        "until_id": "2128575426490441855",
        "sort_order": "relevancy",
        "post.fields": ",".join(POST_FIELDS),
    }
    assert sent_query(route) == sent
    assert result.meta.request == {
        **sent,
        "max_results": 100,
        "post.fields": POST_FIELDS,
    }


@pytest.mark.parametrize(
    ("given", "problem"),
    [
        ({"max_results": 9}, "max_results takes an integer from 10 to 100, not 9"),
        ({"max_results": 101}, "max_results takes an integer from 10 to 100, not 101"),
        ({"max_results": 500}, "max_results takes an integer from 10 to 100, not 500"),
        (
            {"start_time": datetime(2026, 12, 1, tzinfo=UTC), "since_id": "2127441407615058272"},
            "give start_time or since_id, not both: at most one may be provided",
        ),
        (
            {"end_time": datetime(2026, 12, 3, tzinfo=UTC), "until_id": "2128575426490441855"},
            "give end_time or until_id, not both: at most one may be provided",
        ),
    ],
)
def test_search_all_posts_refuses_before_the_call(
    respx_mock: respx.MockRouter, given: dict[str, Any], problem: str
) -> None:
    """A page past 100 posts, though X takes up to 500, since one call returns 100 at most
    (ADR-0001, decision 4; https://github.com/xippios/sdk-x/issues/117); and an id beside its
    time, of which the OpenAPI document's ``searchPostsAll`` allows "at most one"."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.search_all_posts("from:USDA", **given)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


def test_search_all_posts_takes_a_query_of_1024_characters(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """1,024 characters at most, as X's pages give the full-archive search for a self-serve app
    (``pages/search-operators.md``, "Query limitations"; ``pages/rate-limits.md``), where the
    wrapper keeps the OpenAPI document's 4,096: 1,025 are refused before the call, 1,024 go out.

    The answer to the query of 1,024 is a recorded page, and the test asserts what was sent
    alone (conventions §10, kind 3)."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.search_all_posts("from:USDA " + "x" * 1015)
    assert str(raised.value) == "query takes at most 1024 characters, not 1025. Nothing was sent."
    assert not respx_mock.calls
    route = replay_fixture("search_posts_all", "usda_ten")
    tasks.search_all_posts("from:USDA " + "x" * 1014)
    assert len(sent_query(route)["query"]) == 1024


def test_search_all_posts_refused_query(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 400 with its parser's words, recorded for this query without ``max_results`` and the
    post fields, which the task sends too. X answers alike at those parameters where it cannot parse
    the query: the refusal names ``query`` as its one parameter, and X answered the two others with
    a page in ``search_posts_all/usda_ten`` (conventions §10, kind 3)."""
    route = replay_fixture("search_posts_all", "unbalanced_parenthesis")
    with pytest.raises(InvalidRequestError, match="mismatched input"):
        tasks.search_all_posts("(from:USDA")
    (refusal,) = body("search_posts_all", "unbalanced_parenthesis")["errors"]
    assert refusal["parameters"] == {"query": [sent_query(route)["query"]]}
    page = recorded("search_posts_all", "usda_ten")
    assert {**sent_query(route), "query": page["query"]} == page


# count_posts


def test_count_posts(replay_fixture: ReplayFixture) -> None:
    """One page of 31 days by day over the full archive."""
    route = replay_fixture("get_posts_counts_all", "usda_by_day")
    result, before, after = call(
        lambda: tasks.count_posts(
            "from:USDA", granularity=Granularity.DAY, start_time=datetime(2026, 7, 31, tzinfo=UTC)
        )
    )
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_day")
    assert_meta(result.meta, "getPostsCountsAll", before, after)
    assert result.meta.request == {
        "query": "from:USDA",
        "granularity": "day",
        "start_time": "2026-07-31T00:00:00Z",
    }
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 31
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data) == 218
    assert page.meta.next_token


def test_count_posts_counts_by_hour_by_default(replay_fixture: ReplayFixture) -> None:
    """Upstream's default granularity, ``hour``, is the task's, and is sent: the page holds
    the 744 hours of 31 days, the most recent first, and the token of the hours before."""
    route = replay_fixture("get_posts_counts_all", "usda_by_hour")
    result = tasks.count_posts("from:USDA", start_time=datetime(2026, 10, 25, tzinfo=UTC))
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_hour")
    assert result.meta.request == {
        "query": "from:USDA",
        "granularity": "hour",
        "start_time": "2026-10-25T00:00:00Z",
    }
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 744
    assert page.data[0].start == datetime(2026, 11, 3, 12, tzinfo=UTC)
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data)
    assert page.meta.next_token


def test_count_posts_second_page(replay_fixture: ReplayFixture) -> None:
    """The first hourly page's ``next_token`` leads to the hours between ``start_time`` and
    that page, which end where it starts."""
    first = GetPostsCountsAllResponse.model_validate(body("get_posts_counts_all", "usda_by_hour"))
    assert first.meta is not None
    assert first.meta.next_token is not None
    assert first.data is not None
    route = replay_fixture("get_posts_counts_all", "usda_by_hour_page_2")
    result = tasks.count_posts(
        "from:USDA",
        start_time=datetime(2026, 10, 25, tzinfo=UTC),
        next_token=first.meta.next_token,
    )
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_hour_page_2")
    assert result.meta.request["next_token"] == first.meta.next_token
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 228
    assert page.data[0].start == datetime(2026, 10, 25, tzinfo=UTC)
    assert page.data[-1].end == first.data[0].start
    assert page.meta.next_token is None


def test_count_posts_by_minute(replay_fixture: ReplayFixture) -> None:
    """Two hours by minute: 120 buckets, each of one minute, in one page."""
    route = replay_fixture("get_posts_counts_all", "usda_by_minute")
    result = tasks.count_posts(
        "from:USDA",
        granularity=Granularity.MINUTE,
        start_time=datetime(2026, 12, 3, 12, tzinfo=UTC),
        end_time=datetime(2026, 12, 3, 14, tzinfo=UTC),
    )
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_minute")
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 120
    assert {bucket.end - bucket.start for bucket in page.data} == {timedelta(minutes=1)}
    assert page.meta.next_token is None


def test_count_posts_since_a_post(replay_fixture: ReplayFixture) -> None:
    """The newest post of a search read before as ``since_id``: the hours from that post's own
    time on, in one page, and ``meta.request`` holds the id
    (https://github.com/xippios/sdk-x/issues/25)."""
    first = SearchPostsRecentResponse.model_validate(body("search_posts_recent", "usda_ten"))
    assert first.meta is not None
    assert first.data is not None
    (newest,) = [post for post in first.data if post.id == first.meta.newest_id]
    route = replay_fixture("get_posts_counts_all", "usda_since_newest")
    result = tasks.count_posts("from:USDA", since_id=newest.id)
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_since_newest")
    assert result.meta.request == {
        "query": "from:USDA",
        "granularity": "hour",
        "since_id": newest.id,
    }
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 20
    assert page.data[0].start == newest.created_at
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data) == 1
    assert page.meta.next_token is None


def test_count_posts_refuses_a_long_query(respx_mock: respx.MockRouter) -> None:
    """1,024 characters at most (``pages/post-counts.md``), refused before the call."""
    with pytest.raises(InvalidRequestError, match="at most 1024 characters"):
        tasks.count_posts("from:USDA " + "x" * 1015)
    assert not respx_mock.calls


@pytest.mark.parametrize(
    ("task", "wrapper", "endpoint"),
    [
        (tasks.count_posts, "get_posts_counts_all", "getPostsCountsAll"),
        (tasks.count_recent_posts, "get_posts_counts_recent", "getPostsCountsRecent"),
    ],
    ids=["count_posts", "count_recent_posts"],
)
def test_the_counts_send_the_ids_beside_the_times(
    replay_fixture: ReplayFixture, task: Callable[..., Result[Any]], wrapper: str, endpoint: str
) -> None:
    """``since_id`` and ``until_id`` go out under X's names beside ``start_time`` and
    ``end_time``, of which the document forbids neither for the counts, and ``meta.request``
    holds each (https://github.com/xippios/sdk-x/issues/25).

    The answer is the recorded daily page, and the test asserts what was sent alone
    (conventions §10, kind 3)."""
    route = replay_fixture(wrapper, "usda_by_day")
    result = task(
        "from:USDA",
        start_time=datetime(2026, 12, 1, tzinfo=UTC),
        end_time=datetime(2026, 12, 3, tzinfo=UTC),
        since_id="2127441407615058272",
        until_id="2128575426490441855",
    )
    sent = {
        "query": "from:USDA",
        "granularity": "hour",
        "start_time": "2026-12-01T00:00:00Z",
        "end_time": "2026-12-03T00:00:00Z",
        "since_id": "2127441407615058272",
        "until_id": "2128575426490441855",
    }
    assert sent_query(route) == sent
    assert result.meta.endpoint == endpoint
    assert result.meta.request == sent


# count_recent_posts


def test_count_recent_posts(replay_fixture: ReplayFixture) -> None:
    """The last seven days by day, eight buckets, oldest first, whose sum is the page's total
    (https://github.com/xippios/sdk-x/issues/22)."""
    route = replay_fixture("get_posts_counts_recent", "usda_by_day")
    result, before, after = call(
        lambda: tasks.count_recent_posts("from:USDA", granularity=Granularity.DAY)
    )
    assert sent_query(route) == recorded("get_posts_counts_recent", "usda_by_day")
    assert_meta(result.meta, "getPostsCountsRecent", before, after)
    assert result.meta.request == {"query": "from:USDA", "granularity": "day"}
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == 8
    assert [bucket.start for bucket in page.data] == sorted(bucket.start for bucket in page.data)
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data) == 56
    assert page.meta.next_token is None


def test_count_recent_posts_sends_the_token_and_the_times(replay_fixture: ReplayFixture) -> None:
    """Upstream's default granularity, ``hour``, is the task's and is sent; the token and the
    times go out as the wrapper sends them, and ``meta.request`` keeps the token as sent.

    The answer is the recorded daily page, since no other page of the recent counts was
    recorded, and the test asserts what was sent alone (conventions §10, kind 3)."""
    route = replay_fixture("get_posts_counts_recent", "usda_by_day")
    assert tasks.count_recent_posts("from:USDA").meta.request == {
        "query": "from:USDA",
        "granularity": "hour",
    }
    assert sent_query(route) == {"query": "from:USDA", "granularity": "hour"}
    result = tasks.count_recent_posts(
        "from:USDA",
        granularity=Granularity.MINUTE,
        next_token="the-next-page-of-the-test",
        start_time=datetime(2026, 10, 28, tzinfo=UTC),
        end_time=datetime(2026, 10, 28, 12, tzinfo=UTC),
    )
    sent = {
        "query": "from:USDA",
        "granularity": "minute",
        "next_token": "the-next-page-of-the-test",
        "start_time": "2026-10-28T00:00:00Z",
        "end_time": "2026-10-28T12:00:00Z",
    }
    assert sent_query(route) == sent
    assert result.meta.request == sent


def test_count_recent_posts_takes_a_query_of_512_characters(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """512 characters at most, as X's pages give the recent counts (``pages/post-counts.md``,
    "Recent counts"; ``pages/rate-limits.md``), where the wrapper keeps the OpenAPI document's
    4,096: 513 are refused before the call, 512 go out.

    The answer to the query of 512 is the recorded daily page, and the test asserts what was
    sent alone (conventions §10, kind 3)."""
    with pytest.raises(InvalidRequestError) as raised:
        tasks.count_recent_posts("from:USDA " + "x" * 503)
    assert str(raised.value) == "query takes at most 512 characters, not 513. Nothing was sent."
    assert not respx_mock.calls
    route = replay_fixture("get_posts_counts_recent", "usda_by_day")
    tasks.count_recent_posts("from:USDA " + "x" * 502)
    assert len(sent_query(route)["query"]) == 512


# get_list_posts


def test_get_list_posts(replay_fixture: ReplayFixture) -> None:
    """Nine posts of the List's members where ten were asked for, three of them long, whose
    whole text comes in ``note_post``, rewritten as their ``text`` is."""
    route = replay_fixture("get_lists_posts", "xdevelopers_list_ten")
    result, before, after = call(lambda: tasks.get_list_posts(LIST_ID))
    assert sent_query(route) == recorded("get_lists_posts", "xdevelopers_list_ten")
    assert_meta(result.meta, "getListsPosts", before, after)
    assert result.meta.request == {"id": LIST_ID, "max_results": 10, "post.fields": POST_FIELDS}
    page = result.data
    assert page.data is not None
    assert len(page.data) == 9
    assert page.data[0].created_at == datetime(2026, 12, 3, 21, 38, 42, tzinfo=UTC)
    long_posts = [post for post in page.data if post.note_post is not None]
    assert {post.note_post.text for post in long_posts if post.note_post} == {TEXT}
    assert len(long_posts) == 3


def test_get_list_posts_unknown_id_is_not_found(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 200 without ``data`` and with a not-found problem, recorded without the post
    fields: X finds no List by this id whatever fields the request asks for (conventions §10,
    kind 3)."""
    replay_fixture("get_lists_posts", "unknown_id")
    with pytest.raises(NotFoundError, match=r"Could not find list with id"):
        tasks.get_list_posts("9000000000000000000", max_results=10)


def test_get_list_posts_of_a_withheld_list_is_an_auth_error(
    respx_mock: respx.MockRouter,
) -> None:
    """X's documented answer for a private List's posts raises ``AuthError`` with X's words,
    where 0.3.0 returned the page (https://github.com/xippios/sdk-x/issues/32).

    NOT RECORDED: ``withheld``, served at the path of a List's posts (conventions §10, kind 2).
    """
    respx_mock.get(f"https://api.x.com/2/lists/{UNKNOWN}/tweets").mock(
        return_value=httpx.Response(200, json=withheld("list"))
    )
    with pytest.raises(AuthError) as raised:
        tasks.get_list_posts(UNKNOWN)
    assert str(raised.value) == (
        f"X refused access (HTTP 200 from GET /2/lists/{UNKNOWN}/tweets): "
        f"Not authorized to see the list with id: [{UNKNOWN}]."
    )
    assert raised.value.status == 200


# get_list_members


def test_get_list_members(replay_fixture: ReplayFixture) -> None:
    """One page of the eight members of a List of @XDevelopers', asked for the user fields
    without ``url``, as the page was recorded, so that it replays as sent; every member is
    another account, its free texts rewritten (https://github.com/xippios/sdk-x/issues/23)."""
    route = replay_fixture("get_lists_members", "xdevelopers_list_ten")
    result, before, after = call(lambda: tasks.get_list_members(LIST_ID))
    assert sent_query(route) == recorded("get_lists_members", "xdevelopers_list_ten")
    assert_meta(result.meta, "getListsMembers", before, after)
    assert result.meta.request == {
        "id": LIST_ID,
        "max_results": 10,
        "user.fields": MEMBER_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 8
    assert {user.username for user in page.data} == {"[username rewritten]"}
    assert all(user.public_metrics is not None for user in page.data)
    assert all(user.url is None for user in page.data)
    assert page.meta.next_token is None


def test_get_list_members_sends_the_page_size_and_the_token(
    replay_fixture: ReplayFixture,
) -> None:
    """The size of the page and the paging token go out as the wrapper sends them, and
    ``meta.request`` keeps the token as sent: X's cursors are data (``_client.py``).

    The answer is the recorded first page of ten, since no other page of members was recorded,
    and the test asserts what was sent alone (conventions §10, kind 3)."""
    route = replay_fixture("get_lists_members", "xdevelopers_list_ten")
    result = tasks.get_list_members(
        LIST_ID, max_results=100, pagination_token="1710000000000000000"
    )
    assert sent_query(route) == {
        "max_results": "100",
        "pagination_token": "1710000000000000000",
        "user.fields": ",".join(MEMBER_FIELDS),
    }
    assert result.meta.request["pagination_token"] == "1710000000000000000"


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ({"id": "not-an-id"}, "id: 'not-an-id' does not match [0-9]{1,19}"),
        ({"id": LIST_ID, "max_results": 0}, "max_results takes an integer from 1 to 100, not 0"),
        (
            {"id": LIST_ID, "max_results": 101},
            "max_results takes an integer from 1 to 100, not 101",
        ),
        ({"id": LIST_ID, "pagination_token": ""}, "pagination_token takes a non-empty string"),
    ],
)
def test_get_list_members_refuses_before_the_call(
    respx_mock: respx.MockRouter, arguments: dict[str, Any], problem: str
) -> None:
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_list_members(**arguments)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


def test_get_list_members_unknown_id_is_not_found(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 200 without ``data`` and with a not-found problem, as ``get_list_posts`` meets it:
    ``NotFoundError`` with X's words, which name the id, where 0.4.0 returned the page
    (ADR-0002, decision 2, amendment of 2026-12-27; https://github.com/xippios/sdk-x/issues/89)."""
    route = replay_fixture("get_lists_members", "unknown_id")
    with pytest.raises(NotFoundError) as raised:
        tasks.get_list_members(UNKNOWN, max_results=1)
    assert str(raised.value) == (
        f"X found nothing (HTTP 200 from GET /2/lists/{UNKNOWN}/members): "
        f"Could not find list with id: [{UNKNOWN}]."
    )
    assert sent_query(route) == recorded("get_lists_members", "unknown_id")


def test_get_list_members_of_a_withheld_list_is_the_page(respx_mock: respx.MockRouter) -> None:
    """A page without ``data`` whose every problem withholds content is returned as sent, since
    only the tasks that return posts raise ``AuthError`` on it (ADR-0002, decision 3, and
    decision 4 with its amendment of 2026-12-27).

    NOT RECORDED: ``withheld``, served at the path of a List's members (conventions §10, kind 2).
    """
    respx_mock.get(f"https://api.x.com/2/lists/{UNKNOWN}/members").mock(
        return_value=httpx.Response(200, json=withheld("list"))
    )
    page = tasks.get_list_members(UNKNOWN).data
    assert page.data is None
    assert page.errors is not None
    assert [problem.resource_id for problem in page.errors] == [UNKNOWN]


@pytest.mark.anyio
async def test_the_list_tools_name_the_error_of_an_unknown_list() -> None:
    """Each tool that takes a List's id says in its description, which an agent reads, that an
    id X does not find raises ``NotFoundError`` (https://github.com/xippios/sdk-x/issues/89)."""
    described = {
        tool.name: " ".join((tool.description or "").split()) for tool in await server.list_tools()
    }
    for name in ("x_get_list", "x_get_list_posts", "x_get_list_members"):
        assert "raises ``NotFoundError``" in described[name], name


def spans(text: str) -> list[set[str]]:
    """The code spans of each sentence of ``text``."""
    sentences = " ".join(text.split()).split(". ")
    return [set(re.findall(r"`+([^`]+)`+", sentence)) for sentence in sentences]


@pytest.mark.anyio
async def test_the_list_tools_say_what_a_withheld_list_returns() -> None:
    """``get_list`` and ``get_list_members`` return the page of a List that X withholds, as the
    tests of the two hold, so one sentence of each tool's description, which an agent reads, names
    the ``data`` that is missing and the ``errors`` that hold X's problem (ADR-0002, decision 4;
    https://github.com/xippios/sdk-x/issues/124)."""
    described = {tool.name: tool.description or "" for tool in await server.list_tools()}
    for name in ("x_get_list", "x_get_list_members"):
        assert {"data", "errors"} in spans(described[name]), name


def test_the_shared_texts_say_what_a_withheld_list_returns() -> None:
    """The README and the docstring of ``tasks.py``, which hold what the tasks share on absence,
    name the two tasks in one sentence with the ``data`` that is missing and the ``errors`` that
    hold X's problem (https://github.com/xippios/sdk-x/issues/124)."""
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    for text in (readme, tasks.__doc__ or ""):
        assert {"get_list", "get_list_members", "data", "errors"} in spans(text)


# get_user_owned_lists


def test_get_user_owned_lists(replay_fixture: ReplayFixture) -> None:
    """The three Lists that @XDevelopers owns on one page of ten, the List of the List fixtures
    among them, each with every ``list.fields`` value (https://github.com/xippios/sdk-x/issues/27).
    """
    route = replay_fixture("get_users_owned_lists", "xdevelopers_ten")
    result, before, after = call(lambda: tasks.get_user_owned_lists(XDEVELOPERS))
    assert sent_query(route) == recorded("get_users_owned_lists", "xdevelopers_ten")
    assert_meta(result.meta, "getUsersOwnedLists", before, after)
    assert result.meta.request == {
        "id": XDEVELOPERS,
        "max_results": 10,
        "list.fields": LIST_FIELDS,
    }
    page = result.data
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 3
    assert page.meta.next_token is None
    assert LIST_ID in {item.id for item in page.data}
    assert {item.name for item in page.data} == {"[name rewritten]"}


def test_get_user_owned_lists_unknown_id_is_not_found(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 200 without ``data`` and with a not-found problem for an id that no user has, as
    ``get_user_posts`` meets it (https://github.com/xippios/sdk-x/issues/63)."""
    replay_fixture("get_users_owned_lists", "unknown_id")
    with pytest.raises(NotFoundError, match=r"Could not find user with id"):
        tasks.get_user_owned_lists(UNKNOWN)


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ({"id": "USDA"}, "id: 'USDA' does not match [0-9]{1,19}"),
        ({"id": USDA, "max_results": 0}, "max_results takes an integer from 1 to 100, not 0"),
        ({"id": USDA, "max_results": 101}, "max_results takes an integer from 1 to 100, not 101"),
        ({"id": USDA, "pagination_token": ""}, "pagination_token takes a non-empty string"),
    ],
)
def test_get_user_owned_lists_refuses_before_the_call(
    respx_mock: respx.MockRouter, arguments: dict[str, Any], problem: str
) -> None:
    with pytest.raises(InvalidRequestError) as raised:
        tasks.get_user_owned_lists(**arguments)
    assert str(raised.value) == f"{problem}. Nothing was sent."
    assert not respx_mock.calls


def test_get_user_owned_lists_asks_for_every_list_field() -> None:
    """A List is billed whatever fields it brings, so the task asks for each that the document
    names (https://github.com/xippios/sdk-x/issues/27)."""
    assert set(tasks.LIST_FIELDS) == set(ListField)


# get_list


def test_get_list(replay_fixture: ReplayFixture) -> None:
    """One List by its id with every ``list.fields`` value, an object in ``data`` and no list
    (https://github.com/xippios/sdk-x/issues/40)."""
    route = replay_fixture("get_lists_by_id", "xdevelopers_list")
    result, before, after = call(lambda: tasks.get_list(LIST_ID))
    assert sent_query(route) == recorded("get_lists_by_id", "xdevelopers_list")
    assert_meta(result.meta, "getListsById", before, after)
    assert result.meta.request == {"id": LIST_ID, "list.fields": LIST_FIELDS}
    item = result.data.data
    assert item is not None
    assert (item.id, item.name, item.private) == (LIST_ID, "[name rewritten]", False)
    assert (item.member_count, item.follower_count) == (8, 307)
    assert item.created_at == datetime(2016, 4, 1, 15, 10, 17, tzinfo=UTC)


def test_get_list_unknown_id_is_not_found(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 200 without ``data`` and with a not-found problem, as ``get_list_posts`` meets it:
    ``NotFoundError`` with X's words, which name the id (ADR-0002, decision 2, the amendment for a
    List by its id; https://github.com/xippios/sdk-x/issues/40)."""
    route = replay_fixture("get_lists_by_id", "unknown_id")
    with pytest.raises(NotFoundError) as raised:
        tasks.get_list(UNKNOWN)
    assert str(raised.value) == (
        f"X found nothing (HTTP 200 from GET /2/lists/{UNKNOWN}): "
        f"Could not find list with id: [{UNKNOWN}]."
    )
    assert sent_query(route) == recorded("get_lists_by_id", "unknown_id")


def test_get_list_of_a_withheld_list_is_the_answer(respx_mock: respx.MockRouter) -> None:
    """An answer without ``data`` whose every problem withholds content is returned as sent, as
    ``get_list_members`` returns it (ADR-0002, decision 4, the amendment for a List by its id).

    NOT RECORDED: ``withheld``, served at the path of a List (conventions §10, kind 2).
    """
    respx_mock.get(f"https://api.x.com/2/lists/{UNKNOWN}").mock(
        return_value=httpx.Response(200, json=withheld("list"))
    )
    answer = tasks.get_list(UNKNOWN).data
    assert answer.data is None
    assert answer.errors is not None
    assert [problem.resource_id for problem in answer.errors] == [UNKNOWN]


def test_get_list_refuses_an_id_that_is_none(respx_mock: respx.MockRouter) -> None:
    for given in ("not-an-id", "1" * 20):
        with pytest.raises(InvalidRequestError) as raised:
            tasks.get_list(given)
        assert str(raised.value) == f"id: '{given}' does not match [0-9]{{1,19}}. Nothing was sent."
    assert not respx_mock.calls


# The Lists without a task


def test_the_lists_that_a_user_follows_have_no_task() -> None:
    """X answered the recorded request for them with HTTP 403, ``client-not-enrolled``
    (``get_users_followed_lists/xdevelopers_five``), so neither the package nor its adapters
    offer a task for them, while their wrapper stands
    (https://github.com/xippios/sdk-x/issues/92)."""
    assert "get_user_followed_lists" not in tasks.__all__
    assert not hasattr(tasks, "get_user_followed_lists")
    assert not hasattr(xippios.x, "get_user_followed_lists")
    assert callable(api.get_users_followed_lists)


# get_usage


def test_get_usage(replay_fixture: ReplayFixture) -> None:
    route = replay_fixture("get_usage", "seven_days")
    result, before, after = call(lambda: tasks.get_usage())
    assert sent_query(route) == recorded("get_usage", "seven_days")
    assert_meta(result.meta, "getUsage", before, after)
    assert result.meta.request == {
        "days": 7,
        "usage.fields": USAGE_FIELDS,
    }
    usage = result.data.data
    assert usage is not None
    assert (usage.project_usage, usage.project_cap, usage.cap_reset_day) == (458, 3_000_000, 29)


def test_get_usage_refuses_days_outside_the_bounds(respx_mock: respx.MockRouter) -> None:
    for days in (0, 91):
        with pytest.raises(InvalidRequestError, match="days"):
            tasks.get_usage(days=days)
    assert not respx_mock.calls


# get_usage_credits


def test_get_usage_credits(replay_fixture: ReplayFixture) -> None:
    """The balance as X sends it, each figure a ``Decimal``; the recording's figures are the
    recorder's invented ones (https://github.com/xippios/sdk-x/issues/26)."""
    route = replay_fixture("get_usage_credits", "balance")
    result, before, after = call(lambda: tasks.get_usage_credits())
    assert sent_query(route) == {}
    assert_meta(result.meta, "getUsageCredits", before, after)
    assert result.meta.request == {}
    balance = result.data.data
    assert balance is not None
    assert isinstance(balance.total_balance, Decimal)
    assert len(balance.free_grants) == 1


# The time of the answer


RETRIEVED = datetime(2026, 10, 29, 18, 0, tzinfo=UTC)
"""A time before the test's clock, which only the client's answer can give a task's ``meta``."""


@pytest.mark.parametrize(
    ("wrapper", "case", "task"),
    [
        (
            "get_users_by_usernames",
            "partial_errors",
            lambda: tasks.get_users(["XDevelopers", "xippiosnouser01"]),
        ),
        ("get_users_posts", "usda_ten", lambda: tasks.get_user_posts(USDA)),
        ("get_posts_by_ids", "most_recent_three", lambda: tasks.get_posts(POSTS)),
        ("search_posts_recent", "usda_ten", lambda: tasks.search_recent_posts("from:USDA")),
        ("search_posts_all", "usda_ten", lambda: tasks.search_all_posts("from:USDA")),
        (
            "get_posts_counts_all",
            "usda_by_day",
            lambda: tasks.count_posts(
                "from:USDA",
                granularity=Granularity.DAY,
                start_time=datetime(2026, 7, 31, tzinfo=UTC),
            ),
        ),
        (
            "get_posts_counts_recent",
            "usda_by_day",
            lambda: tasks.count_recent_posts("from:USDA", granularity=Granularity.DAY),
        ),
        ("get_lists_by_id", "xdevelopers_list", lambda: tasks.get_list(LIST_ID)),
        ("get_lists_posts", "xdevelopers_list_ten", lambda: tasks.get_list_posts(LIST_ID)),
        ("get_lists_members", "xdevelopers_list_ten", lambda: tasks.get_list_members(LIST_ID)),
        ("get_usage", "seven_days", lambda: tasks.get_usage()),
    ],
    ids=[
        "get_users",
        "get_user_posts",
        "get_posts",
        "search_recent_posts",
        "search_all_posts",
        "count_posts",
        "count_recent_posts",
        "get_list",
        "get_list_posts",
        "get_list_members",
        "get_usage",
    ],
)
def test_retrieved_at_is_the_clients_time_of_the_answer(
    replay_fixture: ReplayFixture,
    monkeypatch: pytest.MonkeyPatch,
    wrapper: str,
    case: str,
    task: Callable[[], Result[Any]],
) -> None:
    """A task gives its ``meta`` the ``retrieved_at`` of the wrapper's ``Answer``, the client's
    fact, and reads no clock of its own (conventions §4)."""
    replay_fixture(wrapper, case)
    real = client.get_answer

    async def dated(*args: Any, **kwargs: Any) -> Answer[Any]:
        return dataclasses.replace(await real(*args, **kwargs), retrieved_at=RETRIEVED)

    monkeypatch.setattr(client, "get_answer", dated)
    assert task().meta.retrieved_at == RETRIEVED


# The MCP server


@pytest.mark.anyio
async def test_the_servers_text_names_the_spend_the_order_and_the_paging() -> None:
    """What an agent reads before it picks a tool: each call spends, the tool that gives the
    user ids, the paging, and no tool that the server lacks
    (https://github.com/xippios/sdk-x/issues/29)."""
    async with Client(server) as mcp:
        text = mcp.instructions
    assert text == tasks.MCP_INSTRUCTIONS
    assert "spends the key's prepaid X credits" in text
    assert "x_get_users turns usernames into the user ids that x_get_user_posts takes" in text
    assert "x_get_users_by_ids reads the users behind the ids that posts and members carry" in text
    assert (
        "x_get_user_owned_lists gives the List ids that x_get_list, x_get_list_posts and "
        "x_get_list_members take"
    ) in text
    assert "x_get_usage_credits gives the credits left" in text
    assert "next_token" in text
    served = {f"x_{name}" for name in tasks.__all__}
    assert set(re.findall(r"\bx_\w+", text)) == served - {"x_get_usage"}


@pytest.mark.anyio
async def test_every_tools_description_names_its_price() -> None:
    """An agent reads what a call spends before it calls the tool."""
    for tool in await server.list_tools():
        assert "Price: " in (tool.description or ""), tool.name


@pytest.mark.anyio
async def test_the_archive_search_shows_a_conversation_with_its_start_time() -> None:
    """The text of ``query``, which an agent reads, names ``start_time`` where it shows the query of
    a conversation: X's document does not state how far back the search reaches without one, so an
    empty page could be read as no conversation (https://github.com/xippios/sdk-x/pull/119)."""
    (tool,) = [tool for tool in await server.list_tools() if tool.name == "x_search_all_posts"]
    text = tool.input_schema["properties"]["query"]["description"]
    _, shown, after = text.partition('``"conversation_id:')
    assert shown
    assert "``start_time``" in after


PAGE_SIZES = {
    "x_get_user_posts": ("/2/users/{id}/tweets", "post"),
    "x_search_recent_posts": ("/2/tweets/search/recent", "post"),
    "x_search_all_posts": ("/2/tweets/search/all", "post"),
    "x_get_user_owned_lists": ("/2/users/{id}/owned_lists", "List"),
    "x_get_list_posts": ("/2/lists/{id}/tweets", "post"),
    "x_get_list_members": ("/2/lists/{id}/members", "member"),
}
"""The path of each tool that takes the size of a page, as the OpenAPI document writes it, and
what the page holds, which X bills one by one."""


@pytest.mark.anyio
async def test_a_default_page_is_xs_own_or_its_argument_says_why_it_is_not() -> None:
    """Where the document gives ``max_results`` another default than the package's, or none, the
    argument's text names X's own, or says that X documents none, and the cost of each post or
    member (sdk-core ADR-0060, decision 8, amendment 2026-12-02). Where the two are equal it says
    neither, so a text that a refresh of the snapshot makes untrue fails there."""
    snapshot = Path(__file__).parents[1] / "docs" / "upstream" / "openapi" / "openapi.json"
    paths = json.loads(snapshot.read_text(encoding="utf-8"))["paths"]
    taken = {
        tool.name: tool.input_schema["properties"]["max_results"]
        for tool in await server.list_tools()
        if "max_results" in tool.input_schema["properties"]
    }
    assert set(taken) == set(PAGE_SIZES)
    for name, argument in taken.items():
        path, item = PAGE_SIZES[name]
        parameters = paths[path]["get"]["parameters"]
        (size,) = [p["schema"] for p in parameters if p.get("name") == "max_results"]
        own = size.get("default")
        text = " ".join(argument["description"].split())
        if argument["default"] == own:
            assert "X documents none" not in text, name
            assert "X's own is" not in text, name
            continue
        assert argument["default"] < (own or size["maximum"]), name
        assert ("X documents none" if own is None else f"X's own is {own}") in text, name
        assert f"since X bills each {item} returned" in text, name


@pytest.mark.anyio
async def test_the_adapters_name_public_pages_and_no_file_of_the_repository() -> None:
    """The wheel ships no page of the snapshot, so what the adapters publish, a tool's
    description and schema and the router's OpenAPI document, names a page by its public URL,
    one that ``FETCHED.md`` records, and no file (https://github.com/xippios/sdk-x/issues/28).
    The URI of a problem's type is a name and no page."""
    url = re.compile(r"https://[\w./-]*[\w/]")
    snapshot = Path(__file__).parents[1] / "docs" / "upstream" / "FETCHED.md"
    app = FastAPI()
    app.include_router(router)
    published = {tool.name: tool.model_dump_json() for tool in await server.list_tools()}
    published["the router"] = json.dumps(app.openapi())
    named: set[str] = set()
    for name, text in published.items():
        files = re.findall(r"[\w/-]+\.(?:md|json|py)\b|pages/|docs/", url.sub("", text))
        assert files == [], name
        named.update(link for link in url.findall(text) if "/2/problems/" not in link)
    assert named
    assert named <= set(url.findall(snapshot.read_text(encoding="utf-8")))


def test_the_caps_hold_a_whole_page() -> None:
    """A page's list is its rows, cut past the byte bound to the row bound, which stays the
    family's 200; the bytes hold 100 posts or 100 users as core serialises them, the counts and
    the Lists of a user keep 64 KB, ``get_list``, ``get_usage`` and ``get_usage_credits``, whose
    answers stay under it, have no entry, and every note names the tool's own parameters
    (https://github.com/xippios/sdk-x/pull/8)."""
    caps = tasks.MCP_CAPS
    assert set(caps) == set(tasks.__all__) - {"get_list", "get_usage", "get_usage_credits"}
    assert {name: (cap.max_rows, cap.max_bytes) for name, cap in caps.items()} == {
        "get_users": (200, 160_000),
        "get_users_by_ids": (200, 160_000),
        "get_user_owned_lists": (200, 65_536),
        "get_user_posts": (200, 140_000),
        "get_posts": (200, 140_000),
        "search_recent_posts": (200, 140_000),
        "search_all_posts": (200, 140_000),
        "count_posts": (200, 65_536),
        "count_recent_posts": (200, 65_536),
        "get_list_posts": (200, 140_000),
        "get_list_members": (200, 160_000),
    }
    tokens = {
        "get_users": "usernames",
        "get_users_by_ids": "ids",
        "get_user_owned_lists": "pagination_token",
        "get_user_posts": "pagination_token",
        "get_posts": "ids",
        "search_recent_posts": "next_token",
        "search_all_posts": "next_token",
        "count_posts": "start_time",
        "count_recent_posts": "start_time",
        "get_list_posts": "pagination_token",
        "get_list_members": "pagination_token",
    }
    for name, cap in caps.items():
        assert cap.note is not None
        assert tokens[name] in cap.note, name


@pytest.mark.anyio
async def test_get_user_posts_tool_end_to_end(replay_fixture: ReplayFixture) -> None:
    route = replay_fixture("get_users_posts", "usda_ten")
    payload = await mcp_call(server, "x_get_user_posts", {"id": USDA})
    assert sent_query(route) == recorded("get_users_posts", "usda_ten")
    assert payload["meta"]["endpoint"] == "getUsersPosts"
    assert payload["meta"]["published_at"] is None
    assert payload["meta"]["request"]["max_results"] == 10
    assert len(payload["data"]["data"]) == 7
    assert payload["data"]["meta"]["next_token"]
    assert "note" not in payload


@pytest.mark.anyio
async def test_get_user_posts_tool_leaves_out_replies_and_reposts(
    replay_fixture: ReplayFixture,
) -> None:
    """The tool takes ``exclude`` as a list of X's values
    (https://github.com/xippios/sdk-x/issues/25)."""
    route = replay_fixture("get_users_posts", "usda_originals_ten")
    payload = await mcp_call(
        server, "x_get_user_posts", {"id": USDA, "exclude": ["replies", "retweets"]}
    )
    assert sent_query(route) == recorded("get_users_posts", "usda_originals_ten")
    assert payload["meta"]["request"]["exclude"] == ["replies", "retweets"]
    assert len(payload["data"]["data"]) == 7


@pytest.mark.anyio
async def test_a_recorded_page_of_100_posts_comes_whole(replay_fixture: ReplayFixture) -> None:
    """@XDevelopers' 100 posts as X sent them, its long posts' ``note_post`` among them, fit
    the post tools' 140,000 bytes: the page comes whole, its ``next_token`` with it."""
    route = replay_fixture("get_users_posts", "xdevelopers_hundred")
    text = await mcp_call_text(server, "x_get_user_posts", {"id": "2244994945", "max_results": 100})
    assert sent_query(route) == recorded("get_users_posts", "xdevelopers_hundred")
    assert 65_536 < len(text.encode()) <= 140_000
    payload = json.loads(text)
    assert "note" not in payload
    assert len(payload["data"]["data"]) == 100
    assert sum(post["note_post"] is not None for post in payload["data"]["data"]) == 2
    assert payload["data"]["meta"]["next_token"]


@pytest.mark.anyio
async def test_get_users_tool_end_to_end(replay_fixture: ReplayFixture) -> None:
    route = replay_fixture("get_users_by_usernames", "partial_errors")
    payload = await mcp_call(
        server, "x_get_users", {"usernames": ["XDevelopers", "xippiosnouser01"]}
    )
    assert sent_query(route) == recorded("get_users_by_usernames", "partial_errors")
    assert [user["username"] for user in payload["data"]["data"]] == ["XDevelopers"]
    assert payload["data"]["errors"][0]["resource_id"] == "xippiosnouser01"


@pytest.mark.anyio
async def test_search_all_posts_tool_end_to_end(replay_fixture: ReplayFixture) -> None:
    route = replay_fixture("search_posts_all", "usda_ten")
    payload = await mcp_call(server, "x_search_all_posts", {"query": "from:USDA"})
    assert sent_query(route) == recorded("search_posts_all", "usda_ten")
    assert payload["meta"]["endpoint"] == "searchPostsAll"
    assert len(payload["data"]["data"]) == 10
    assert payload["data"]["meta"]["next_token"]
    assert "note" not in payload


@pytest.mark.anyio
async def test_get_list_tool_end_to_end(replay_fixture: ReplayFixture) -> None:
    route = replay_fixture("get_lists_by_id", "xdevelopers_list")
    payload = await mcp_call(server, "x_get_list", {"id": LIST_ID})
    assert sent_query(route) == recorded("get_lists_by_id", "xdevelopers_list")
    assert payload["meta"]["endpoint"] == "getListsById"
    assert (payload["data"]["data"]["id"], payload["data"]["data"]["member_count"]) == (LIST_ID, 8)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("tool", "wrapper", "path"),
    [
        ("x_search_recent_posts", "search_posts_recent", "/2/tweets/search/recent"),
        ("x_search_all_posts", "search_posts_all", "/2/tweets/search/all"),
    ],
    ids=["x_search_recent_posts", "x_search_all_posts"],
)
async def test_a_page_of_100_posts_comes_whole(
    respx_mock: respx.MockRouter, tool: str, wrapper: str, path: str
) -> None:
    """100 posts with 302-character texts, the longest that X sent without a ``note_post``
    (``docs/upstream/OBSERVED.md``, "The text of a long post is cut"), each a reply that quotes
    a post, the most that its fields name, fit the post tools' 140,000 bytes: the page comes
    whole, its ``next_token`` with it.

    NOT RECORDED: the search's own ``usda_ten``, its ten posts ten times over without a
    ``note_post``, each text 302 letters, and each answering a user of a 19-digit id and
    referencing two posts of 19-digit ids (conventions §10, kind 4).
    """
    answer = body(wrapper, "usda_ten")
    longest = {
        "text": "x" * 302,
        "author_id": "1" * 19,
        "in_reply_to_user_id": "2" * 19,
        "referenced_posts": [
            {"type": "replied_to", "id": "3" * 19},
            {"type": "quoted", "id": "4" * 19},
        ],
    }
    posts = [
        {name: value for name, value in post.items() if name != "note_post"}
        for post in answer["data"]
    ]
    answer["data"] = [{**post, **longest} for post in posts * 10]
    answer["meta"]["result_count"] = len(answer["data"])
    respx_mock.get(f"https://api.x.com{path}").mock(return_value=httpx.Response(200, json=answer))
    text = await mcp_call_text(server, tool, {"query": "from:USDA", "max_results": 100})
    assert 65_536 < len(text.encode()) <= 140_000, len(text.encode())
    payload = json.loads(text)
    assert "note" not in payload
    assert len(payload["data"]["data"]) == 100
    assert payload["data"]["meta"]["next_token"] == answer["meta"]["next_token"]


@pytest.mark.anyio
async def test_a_page_of_100_members_comes_whole(respx_mock: respx.MockRouter) -> None:
    """100 members with the longest free texts that a user holds, a ``description`` of 160
    characters, a ``name`` of 50 and a ``location`` of 30, fit ``get_list_members``' 160,000
    bytes: the page comes whole, its ``next_token`` with it.

    NOT RECORDED: ``get_lists_members/xdevelopers_list_ten``'s first member under 100 ids, its
    free texts at their longest, and a ``next_token`` in its ``meta`` (conventions §10, kind 4).
    """
    answer = body("get_lists_members", "xdevelopers_list_ten")
    member = {**answer["data"][0], "description": "x" * 160, "name": "x" * 50, "location": "x" * 30}
    answer["data"] = [{**member, "id": str(1000 + n)} for n in range(100)]
    answer["meta"] = {"result_count": 100, "next_token": "1710000000000000000"}
    respx_mock.get(f"https://api.x.com/2/lists/{LIST_ID}/members").mock(
        return_value=httpx.Response(200, json=answer)
    )
    text = await mcp_call_text(server, "x_get_list_members", {"id": LIST_ID, "max_results": 100})
    assert 65_536 < len(text.encode()) <= 160_000, "over the default, under the tool's own"
    payload = json.loads(text)
    assert "note" not in payload
    assert len(payload["data"]["data"]) == 100
    assert payload["data"]["meta"]["next_token"] == "1710000000000000000"


@pytest.mark.anyio
async def test_a_page_of_100_lists_comes_whole(respx_mock: respx.MockRouter) -> None:
    """100 Lists with the longest free texts that X lets a List hold, a ``name`` of 25 characters
    and a ``description`` of 100 (``CreateListsRequest``), each of three bytes, fit
    ``get_user_owned_lists``' 64 KB: the page comes whole, its ``next_token`` with it.

    NOT RECORDED: ``get_users_owned_lists/xdevelopers_ten``'s first List under 100 ids, its free
    texts at their longest, and a ``next_token`` in its ``meta`` (conventions §10, kind 4).
    """
    answer = body("get_users_owned_lists", "xdevelopers_ten")
    item = {**answer["data"][0], "name": "\u6587" * 25, "description": "\u6587" * 100}
    answer["data"] = [{**item, "id": str(1000 + n)} for n in range(100)]
    answer["meta"] = {"result_count": 100, "next_token": "1710000000000000000"}
    respx_mock.get(f"https://api.x.com/2/users/{XDEVELOPERS}/owned_lists").mock(
        return_value=httpx.Response(200, json=answer)
    )
    text = await mcp_call_text(
        server, "x_get_user_owned_lists", {"id": XDEVELOPERS, "max_results": 100}
    )
    assert 32_100 < len(text.encode()) <= 65_536, "past the bound in Latin, under the tool's own"
    payload = json.loads(text)
    assert "note" not in payload
    assert len(payload["data"]["data"]) == 100
    assert payload["data"]["meta"]["next_token"] == "1710000000000000000"


def posts_past_the_bound() -> Any:
    """``search_posts_recent/usda_ten``'s ten posts ten times over, each text 280 characters
    of three bytes, 193 KB as core serialises them: past the post tools' 140,000 bytes."""
    answer = body("search_posts_recent", "usda_ten")
    answer["data"] = [{**post, "text": "\u4e2d" * 280} for post in answer["data"] * 10]
    answer["meta"]["result_count"] = len(answer["data"])
    return answer


@pytest.mark.anyio
async def test_a_page_past_its_byte_bound_keeps_the_posts_that_fit(
    respx_mock: respx.MockRouter,
) -> None:
    """The same 100 posts in a script of three bytes a character pass the 140,000 bytes:
    the posts that fit come, the page's other fields whole, its ``next_token`` kept, which
    leads past the posts the cut left out, and the note names the tool's parameters.

    NOT RECORDED: ``posts_past_the_bound``, a recorded page changed in memory (conventions
    §10, kind 4).
    """
    answer = posts_past_the_bound()
    respx_mock.get("https://api.x.com/2/tweets/search/recent").mock(
        return_value=httpx.Response(200, json=answer)
    )
    text = await mcp_call_text(
        server, "x_search_recent_posts", {"query": "from:USDA", "max_results": 100}
    )
    assert len(text.encode()) <= 140_000
    payload = json.loads(text)
    shown = len(payload["data"]["data"])
    assert 0 < shown < 100
    posts = [post["id"] for post in answer["data"]]
    assert [post["id"] for post in payload["data"]["data"]] == posts[:shown], "newest first"
    assert payload["data"]["meta"]["next_token"] == answer["meta"]["next_token"]
    assert payload["data"]["meta"]["result_count"] == 100
    assert payload["meta"]["endpoint"] == "searchPostsRecent"
    note = tasks.MCP_CAPS["search_recent_posts"].note
    assert payload["note"] == (
        f"showing {shown} of 100 rows (cap: 200 rows or 140000 bytes); {note}"
    )


@pytest.mark.anyio
async def test_minute_counts_over_a_long_range_are_cut_with_the_note(
    respx_mock: respx.MockRouter,
) -> None:
    """930 buckets pass the 64 KB ``count_posts`` keeps: the buckets are cut to the
    family's 200 rows, the oldest first as sent, ``total_post_count`` and the
    ``next_token`` kept, and the note points to day or hour buckets and a shorter range.

    NOT RECORDED: ``get_posts_counts_all/usda_by_day``, its 31 buckets thirty times over,
    standing for 930 minutes (conventions §10, kind 4).
    """
    answer = body("get_posts_counts_all", "usda_by_day")
    answer["data"] = answer["data"] * 30
    respx_mock.get("https://api.x.com/2/tweets/counts/all").mock(
        return_value=httpx.Response(200, json=answer)
    )
    text = await mcp_call_text(
        server, "x_count_posts", {"query": "from:USDA", "granularity": "minute"}
    )
    assert len(text.encode()) <= 65_536
    payload = json.loads(text)
    starts = [datetime.fromisoformat(bucket["start"]) for bucket in answer["data"]]
    assert [datetime.fromisoformat(bucket["start"]) for bucket in payload["data"]["data"]] == (
        starts[:200]
    )
    assert payload["data"]["meta"]["next_token"] == answer["meta"]["next_token"]
    assert payload["data"]["meta"]["total_post_count"] == answer["meta"]["total_tweet_count"]
    note = tasks.MCP_CAPS["count_posts"].note
    assert payload["note"] == f"showing 200 of 930 rows (cap: 200 rows or 65536 bytes); {note}"


@pytest.mark.anyio
async def test_a_month_of_hour_counts_comes_whole(replay_fixture: ReplayFixture) -> None:
    """744 buckets, a page of 31 days by hour, fit the 64 KB ``count_posts`` keeps and
    come whole, past the family's 200 rows, since rows are cut only past the byte bound."""
    route = replay_fixture("get_posts_counts_all", "usda_by_hour")
    text = await mcp_call_text(
        server, "x_count_posts", {"query": "from:USDA", "start_time": "2026-10-25T00:00:00Z"}
    )
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_hour")
    assert 0 < len(text.encode()) <= 65_536
    payload = json.loads(text)
    assert "note" not in payload
    assert len(payload["data"]["data"]) == 744
    assert payload["data"]["meta"]["next_token"]


def problem() -> Any:
    """The problem X answers for a username it does not find, ``partial_errors``' first."""
    return body("get_users_by_usernames", "partial_errors")["errors"][0]


@pytest.mark.anyio
async def test_a_page_with_errors_past_its_byte_bound_is_a_preview(
    respx_mock: respx.MockRouter,
) -> None:
    """A page that carries ``errors`` beside ``data`` holds two lists, so core does not cut
    its rows: past the bound it is a note and a preview, which loses the ``next_token``.

    NOT RECORDED: ``posts_past_the_bound``, a recorded page changed in memory, with the
    problem of another recorded one (conventions §10, kind 4).
    """
    answer = {**posts_past_the_bound(), "errors": [problem()]}
    respx_mock.get("https://api.x.com/2/tweets/search/recent").mock(
        return_value=httpx.Response(200, json=answer)
    )
    payload = await mcp_call(
        server, "x_search_recent_posts", {"query": "from:USDA", "max_results": 100}
    )
    assert set(payload) == {"note", "preview"}
    note = tasks.MCP_CAPS["search_recent_posts"].note
    assert payload["note"].endswith(f"over the cap of 140000; {note}")
    assert answer["meta"]["next_token"] not in payload["preview"]


def users_with_posts(text: str) -> Any:
    """100 users, ``xdevelopers_post_fields``' user under 100 ids, each with a post of 280
    characters of ``text`` in ``includes.posts``, built in memory."""
    recorded = body("get_users_by_usernames", "xdevelopers_post_fields")
    user, post = recorded["data"][0], recorded["includes"]["posts"][0]
    return {
        "data": [{**user, "id": str(1000 + n)} for n in range(100)],
        "includes": {
            "posts": [{**post, "id": str(5000 + n), "text": text * 280} for n in range(100)]
        },
    }


@pytest.mark.anyio
async def test_a_lookup_cut_keeps_its_includes_whole(respx_mock: respx.MockRouter) -> None:
    """100 users with their posts in Latin text pass ``get_users``' 160,000 bytes: the
    users that fit come, and ``includes``, another field of the page, stays whole.

    NOT RECORDED: ``users_with_posts``, a recorded lookup changed in memory (conventions §10,
    kind 4).
    """
    answer = users_with_posts("x")
    respx_mock.get("https://api.x.com/2/users/by").mock(
        return_value=httpx.Response(200, json=answer)
    )
    payload = await mcp_call(
        server, "x_get_users", {"usernames": ["XDevelopers"], "expansions": ["most_recent_post_id"]}
    )
    shown = len(payload["data"]["data"])
    assert 0 < shown < 100
    assert len(payload["data"]["includes"]["posts"]) == 100
    assert payload["note"].startswith(f"showing {shown} of 100 rows (cap: 200 rows or 160000 ")


@pytest.mark.anyio
async def test_a_lookup_whose_includes_alone_pass_the_bound_is_a_preview(
    respx_mock: respx.MockRouter,
) -> None:
    """The same users with posts of three-byte text: ``includes`` alone passes the 160,000
    bytes, so no cut of the users fits, and the page is a note and a preview. A lookup
    with a problem in ``errors``, a username X does not find, is a preview past the bound
    too, as the post tools' page is above.

    NOT RECORDED: ``users_with_posts``, a recorded lookup changed in memory, the second with
    the problem of another recorded one (conventions §10, kind 4).
    """
    for answer in (users_with_posts("\u4e2d"), {**users_with_posts("x"), "errors": [problem()]}):
        respx_mock.get("https://api.x.com/2/users/by").mock(
            return_value=httpx.Response(200, json=answer)
        )
        payload = await mcp_call(
            server,
            "x_get_users",
            {"usernames": ["XDevelopers"], "expansions": ["most_recent_post_id"]},
        )
        assert set(payload) == {"note", "preview"}
        note = tasks.MCP_CAPS["get_users"].note
        assert payload["note"].endswith(f"over the cap of 160000; {note}")


@pytest.mark.anyio
async def test_an_upstream_refusal_is_an_error_answer(replay_fixture: ReplayFixture) -> None:
    """X's HTTP 400 comes back as the family's error text, never raised (conventions §8).

    It was recorded without ``max_results`` and the post fields: X refuses a query that it
    cannot parse whatever else the request asks for (conventions §10, kind 3)."""
    replay_fixture("search_posts_recent", "unbalanced_parenthesis")
    text = await mcp_call_text(
        server, "x_search_recent_posts", {"query": "(from:USDA", "max_results": 10}
    )
    assert text.startswith(
        "error: InvalidRequestError: X refused the request "
        "(HTTP 400 from GET /2/tweets/search/recent): "
    )
    assert "mismatched input" in text


@pytest.mark.anyio
async def test_an_unknown_list_is_a_not_found_answer(replay_fixture: ReplayFixture) -> None:
    """The ``NotFoundError`` of a List id X does not find, recorded without the post fields:
    X finds no List by it whatever fields the request asks for (conventions §10, kind 3)."""
    replay_fixture("get_lists_posts", "unknown_id")
    text = await mcp_call_text(
        server, "x_get_list_posts", {"id": "9000000000000000000", "max_results": 10}
    )
    assert text == (
        "error: NotFoundError: X found nothing "
        "(HTTP 200 from GET /2/lists/9000000000000000000/tweets): "
        "Could not find list with id: [9000000000000000000]."
    )


@pytest.mark.anyio
async def test_an_unknown_list_by_its_id_is_a_not_found_answer(
    replay_fixture: ReplayFixture,
) -> None:
    replay_fixture("get_lists_by_id", "unknown_id")
    text = await mcp_call_text(server, "x_get_list", {"id": UNKNOWN})
    assert text == (
        "error: NotFoundError: X found nothing "
        f"(HTTP 200 from GET /2/lists/{UNKNOWN}): "
        f"Could not find list with id: [{UNKNOWN}]."
    )


@pytest.mark.anyio
async def test_the_members_of_an_unknown_list_are_a_not_found_answer(
    replay_fixture: ReplayFixture,
) -> None:
    replay_fixture("get_lists_members", "unknown_id")
    text = await mcp_call_text(server, "x_get_list_members", {"id": UNKNOWN, "max_results": 1})
    assert text == (
        "error: NotFoundError: X found nothing "
        f"(HTTP 200 from GET /2/lists/{UNKNOWN}/members): "
        f"Could not find list with id: [{UNKNOWN}]."
    )


@pytest.mark.anyio
async def test_a_withheld_user_is_an_auth_error_answer(respx_mock: respx.MockRouter) -> None:
    """The ``AuthError`` of a user whose posts X withholds, as an agent reads it.

    NOT RECORDED: ``withheld``, served at the path of a user's posts (conventions §10, kind 2).
    """
    respx_mock.get(f"https://api.x.com/2/users/{UNKNOWN}/tweets").mock(
        return_value=httpx.Response(200, json=withheld("user"))
    )
    text = await mcp_call_text(server, "x_get_user_posts", {"id": UNKNOWN})
    assert text == (
        "error: AuthError: X refused access "
        f"(HTTP 200 from GET /2/users/{UNKNOWN}/tweets): "
        f"Not authorized to see the user with id: [{UNKNOWN}]."
    )


@pytest.mark.anyio
async def test_an_unknown_user_of_the_owned_lists_is_a_not_found_answer(
    replay_fixture: ReplayFixture,
) -> None:
    replay_fixture("get_users_owned_lists", "unknown_id")
    text = await mcp_call_text(server, "x_get_user_owned_lists", {"id": UNKNOWN})
    assert text == (
        "error: NotFoundError: X found nothing "
        f"(HTTP 200 from GET /2/users/{UNKNOWN}/owned_lists): "
        f"Could not find user with id: [{UNKNOWN}]."
    )


# The HTTP router


@pytest.fixture
def http() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_count_posts_route_end_to_end(replay_fixture: ReplayFixture, http: TestClient) -> None:
    route = replay_fixture("get_posts_counts_all", "usda_by_day")
    answer = http.get(
        "/x/count_posts",
        params={"query": "from:USDA", "granularity": "day", "start_time": "2026-07-31T00:00:00Z"},
    )
    assert answer.status_code == 200
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_day")
    assert answer.json()["meta"]["endpoint"] == "getPostsCountsAll"
    assert len(answer.json()["data"]["data"]) == 31


def test_get_posts_route_end_to_end(replay_fixture: ReplayFixture, http: TestClient) -> None:
    """A list of ids makes the route a ``POST`` with a JSON body (sdk-core ADR-0007)."""
    route = replay_fixture("get_posts_by_ids", "most_recent_three")
    answer = http.post("/x/get_posts", json={"ids": POSTS})
    assert answer.status_code == 200
    assert sent_query(route) == recorded("get_posts_by_ids", "most_recent_three")
    assert answer.json()["meta"]["endpoint"] == "getPostsByIds"
    assert [post["id"] for post in answer.json()["data"]["data"]] == POSTS


def test_get_list_members_route_end_to_end(replay_fixture: ReplayFixture, http: TestClient) -> None:
    route = replay_fixture("get_lists_members", "xdevelopers_list_ten")
    answer = http.get("/x/get_list_members", params={"id": LIST_ID})
    assert answer.status_code == 200
    assert sent_query(route) == recorded("get_lists_members", "xdevelopers_list_ten")
    assert len(answer.json()["data"]["data"]) == 8


def test_the_members_of_an_unknown_list_are_a_404(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    replay_fixture("get_lists_members", "unknown_id")
    answer = http.get("/x/get_list_members", params={"id": UNKNOWN, "max_results": 1})
    assert answer.status_code == 404
    assert f"Could not find list with id: [{UNKNOWN}]." in answer.json()["detail"]


def test_search_all_posts_and_get_list_routes_end_to_end(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    """Neither task takes a list, so each route is a ``GET`` (sdk-core ADR-0007), and a page past
    100 posts is a refusal of its own, a 422 (conventions §9)."""
    search = replay_fixture("search_posts_all", "usda_none")
    given = {
        "query": "from:USDA",
        "start_time": "2026-10-03T00:00:00Z",
        "end_time": "2026-10-05T00:00:00Z",
    }
    found = http.get("/x/search_all_posts", params=given)
    assert found.status_code == 200
    assert sent_query(search) == recorded("search_posts_all", "usda_none")
    assert found.json()["data"]["meta"]["result_count"] == 0
    refused = http.get("/x/search_all_posts", params={"query": "from:USDA", "max_results": "101"})
    assert refused.status_code == 422
    assert search.call_count == 1
    one = replay_fixture("get_lists_by_id", "xdevelopers_list")
    item = http.get("/x/get_list", params={"id": LIST_ID})
    assert item.status_code == 200
    assert sent_query(one) == recorded("get_lists_by_id", "xdevelopers_list")
    assert item.json()["data"]["data"]["id"] == LIST_ID


def test_an_unknown_list_by_its_id_is_a_404(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    replay_fixture("get_lists_by_id", "unknown_id")
    answer = http.get("/x/get_list", params={"id": UNKNOWN})
    assert answer.status_code == 404
    assert f"Could not find list with id: [{UNKNOWN}]." in answer.json()["detail"]


def test_get_users_route_end_to_end(replay_fixture: ReplayFixture, http: TestClient) -> None:
    replay_fixture("get_users_by_usernames", "xdevelopers_post_fields")
    answer = http.post(
        "/x/get_users", json={"usernames": ["XDevelopers"], "expansions": ["most_recent_post_id"]}
    )
    assert answer.status_code == 200
    assert answer.json()["meta"]["request"]["expansions"] == ["most_recent_post_id"]


def test_get_user_posts_route_takes_a_json_body(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    """The list of ``exclude`` makes the route a ``POST`` with a JSON body, as a list of
    usernames does ``get_users``' (sdk-core ADR-0007), and a ``GET`` is not answered
    (https://github.com/xippios/sdk-x/issues/25)."""
    route = replay_fixture("get_users_posts", "usda_originals_ten")
    answer = http.post("/x/get_user_posts", json={"id": USDA, "exclude": ["replies", "retweets"]})
    assert answer.status_code == 200
    assert sent_query(route) == recorded("get_users_posts", "usda_originals_ten")
    assert answer.json()["meta"]["request"]["exclude"] == ["replies", "retweets"]
    assert len(answer.json()["data"]["data"]) == 7
    assert http.get("/x/get_user_posts", params={"id": USDA}).status_code == 405
    assert route.call_count == 1


def test_get_users_by_ids_route_takes_a_json_body(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    """The list of ids makes the route a ``POST`` with a JSON body, as the usernames do
    ``get_users``' (sdk-core ADR-0007); a new task, it moves no route of 0.3.0."""
    route = replay_fixture("get_users_by_ids", "three_accounts")
    answer = http.post("/x/get_users_by_ids", json={"ids": [XDEVELOPERS, USDA, FAO]})
    assert answer.status_code == 200
    assert sent_query(route) == recorded("get_users_by_ids", "three_accounts")
    assert len(answer.json()["data"]["data"]) == 3
    assert http.get("/x/get_users_by_ids", params={"ids": USDA}).status_code == 405
    assert route.call_count == 1


def test_get_user_owned_lists_and_credits_routes_end_to_end(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    """A task without a list argument is a ``GET`` (sdk-core ADR-0007)."""
    lists = replay_fixture("get_users_owned_lists", "xdevelopers_ten")
    credits = replay_fixture("get_usage_credits", "balance")
    owned = http.get("/x/get_user_owned_lists", params={"id": XDEVELOPERS})
    assert owned.status_code == 200
    assert sent_query(lists) == recorded("get_users_owned_lists", "xdevelopers_ten")
    assert len(owned.json()["data"]["data"]) == 3
    balance = http.get("/x/get_usage_credits")
    assert balance.status_code == 200
    assert credits.call_count == 1
    assert set(balance.json()["data"]["data"]) == {
        "total_balance",
        "prepaid_balance",
        "free_balance",
        "free_grants",
    }


def test_the_routes_answer_errors_as_problems(
    replay_fixture: ReplayFixture, http: TestClient
) -> None:
    """``NotFoundError`` is a 404 problem, a refusal before the call a 422 (conventions §9)."""
    replay_fixture("get_users_posts", "unknown_id")
    missing = http.post("/x/get_user_posts", json={"id": "9000000000000000000"})
    assert missing.status_code == 404
    assert "Could not find user with id" in missing.json()["detail"]
    refused = http.get("/x/get_list_posts", params={"id": "not-an-id"})
    assert refused.status_code == 422


# The live tests' nightly rule


@pytest.fixture(scope="module")
def live() -> ModuleType:
    """``tests/test_live.py`` as a module, for its rule; its tests stay marked ``live``."""
    path = Path(__file__).parent / "test_live.py"
    spec = importlib.util.spec_from_file_location("x_test_live", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sent(live: ModuleType, day: date) -> set[str]:
    """The tasks whose live test a run on ``day`` sends; every other one skips, giving the
    nightly run's reason alone."""
    tests: set[str] = set()
    reasons: set[str] = set()
    for task in tasks.__all__:
        try:
            live.skip_unless_its_turn(task, day)
        except pytest.skip.Exception as skipped:
            reasons.add(str(skipped.msg))
        else:
            tests.add(task)
    assert all(re.fullmatch(r"the nightly run [^()]*locally", reason) for reason in reasons)
    return tests


def test_the_nightly_run_sends_one_billable_test_and_the_two_unpriced(
    live: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scheduled run sends the live test of the task whose turn it is by the day's number,
    one billable call, and those of the usage and the credit balance, for which X's pricing
    page states no price; the eleven others skip there
    (https://github.com/xippios/sdk-x/issues/30)."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    for night in range(len(tasks.__all__)):
        day = date(2026, 12, 5) + timedelta(days=night)
        assert live.tonight(day) in live.BILLABLE
        assert sent(live, day) == {live.tonight(day), *live.UNPRICED}


def test_every_task_runs_within_twelve_nights(
    live: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The turn goes round the twelve billable tasks, one a night, so that any twelve nights in a
    row send each of their tests once and every live test, across a year's end and a leap day
    too."""
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    assert len(live.BILLABLE) == 12
    for first in (date(2026, 12, 27), date(2028, 2, 25)):
        days = [first + timedelta(days=night) for night in range(12)]
        assert sorted(live.tonight(day) for day in days) == sorted(live.BILLABLE)
        assert set().union(*(sent(live, day) for day in days)) == set(tasks.__all__)


def test_the_nightly_run_reads_every_night_what_x_states_no_price_for(live: ModuleType) -> None:
    """``UNPRICED`` are the tasks whose docstring says that X's pricing page states no price,
    and ``BILLABLE`` the others, in the order of ``tasks.__all__``."""
    unpriced = {
        task
        for task in tasks.__all__
        if "pricing.md states none"
        in " ".join((inspect.getdoc(getattr(tasks, task)) or "").split())
    }
    assert set(live.UNPRICED) == unpriced == {"get_usage", "get_usage_credits"}
    assert tuple(task for task in tasks.__all__ if task not in unpriced) == live.BILLABLE


def test_a_run_off_the_schedule_sends_every_live_test(
    live: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run on ``workflow_dispatch``, on another event and a local one skip none."""
    for event in ("workflow_dispatch", "push"):
        monkeypatch.setenv("GITHUB_EVENT_NAME", event)
        assert sent(live, date(2026, 12, 5)) == set(tasks.__all__)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    assert sent(live, date(2026, 12, 5)) == set(tasks.__all__)


def test_every_task_has_one_live_test_that_takes_its_turn(live: ModuleType) -> None:
    """One smoke test per task and no other, each through the fixture that skips it on the
    nights that are not its turn."""
    names = {name for name in dir(live) if name.startswith("test_")}
    assert names == {f"test_{task}" for task in tasks.__all__}
    marks = [(mark.name, mark.args) for mark in live.pytestmark]
    assert ("usefixtures", ("nightly_turn",)) in marks
