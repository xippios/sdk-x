"""Replay tests for the fifteen endpoint wrappers (layer 1), one per recorded case.

The fixtures were recorded on 2026-10-29, 2026-12-04 and 2026-12-27 from @XDevelopers, @USDA and
@FAO and from a List @XDevelopers owns, with the free text rewritten by the recorder
(``scripts/record_fixture.py``), so every ``text`` and ``description`` reads as its
placeholder, and so do the ``name``, ``username`` and ``location`` of the List's members and
the ``name`` of every List; the credit balance's figures are the recorder's invented ones.
Each test calls the wrapper with the parameters the fixture was recorded with, compares
what was sent with ``sent_query`` and reads the page, the ``payload`` of core's ``Answer``; a
page is dumped with ``dump_upstream`` and read back to the same model.

Then the value sets of ``models.py``, which are written by hand, each against the OpenAPI
document of the snapshot (sdk-core ADR-0061, decision 12).
"""

import inspect
import json
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from pydantic import BaseModel
from xippios.core import Answer, AuthError, InvalidRequestError
from xippios.core.testing import (
    ReplayFixture,
    assert_time_between,
    fixture_path,
    load_fixture,
    recorded_query,
    sent_query,
    sent_urls,
)

from xippios.x import api, models, tasks
from xippios.x.api._query import ID, USERNAME, instant
from xippios.x.models import (
    ConnectionStatus,
    Exclude,
    GetListsByIdResponse,
    GetListsMembersResponse,
    GetListsPostsResponse,
    GetPostsByIdsResponse,
    GetPostsCountsAllResponse,
    GetPostsCountsRecentResponse,
    GetUsageCreditsResponse,
    GetUsageResponse,
    GetUsersByIdsResponse,
    GetUsersByUsernamesResponse,
    GetUsersOwnedListsResponse,
    GetUsersPostsResponse,
    Granularity,
    ListExpansion,
    ListField,
    PostExpansion,
    PostField,
    PostReferencedPost,
    PostWithheldScope,
    ReferencedPostType,
    SearchPostsAllResponse,
    SearchPostsRecentResponse,
    SortOrder,
    UsageField,
    UserExpansion,
    UserField,
    UserWithheldScope,
)

pytestmark = pytest.mark.anyio

FIXTURES = Path(__file__).parent / "fixtures"
TEXT = "[text rewritten]"
DESCRIPTION = "[description rewritten]"
TASK_USER_FIELDS = [
    UserField.CREATED_AT,
    UserField.DESCRIPTION,
    UserField.LOCATION,
    UserField.PROTECTED,
    UserField.PUBLIC_METRICS,
    UserField.VERIFIED_TYPE,
    UserField.URL,
]
TASK_POST_FIELDS = [
    PostField.CREATED_AT,
    PostField.LANG,
    PostField.PUBLIC_METRICS,
    PostField.CONVERSATION_ID,
    PostField.AUTHOR_ID,
    PostField.IN_REPLY_TO_USER_ID,
    PostField.REFERENCED_POSTS,
    PostField.NOTE_POST,
]
EARLIER_POST_FIELDS = TASK_POST_FIELDS[:4]
"""The post fields of the fixtures recorded before the four of
https://github.com/xippios/sdk-x/issues/24, ``xdevelopers_ten`` and ``fao_ten``."""
MEMBER_USER_FIELDS = [field for field in TASK_USER_FIELDS if field is not UserField.URL]
"""The tasks' user fields but ``url``, which the recorder refuses for a List's members."""
ACCOUNTS = {"2244994945": "XDevelopers", "61853389": "USDA", "19649135": "FAO"}
START = datetime(2026, 7, 31, tzinfo=UTC)
LIST_ID = "715919216927322112"
"""The List of @XDevelopers' the List fixtures are recorded from (``record_fixture.LISTS``)."""
XDEVELOPERS = "2244994945"
UNKNOWN = "9000000000000000000"
"""The id of no user and of no List, which the recordings of an unknown id send."""
RECENT = ["2114879022433800258", "2115806101480337475", "2115789000682180921"]
"""The most recent post of each of the three accounts at the recording of 2026-10-29."""
CONVERSATION = "2128575426490441855"
"""The post of @USDA's that started the conversation recorded on 2026-12-04."""


def recorded(wrapper: str, case: str) -> dict[str, str]:
    return recorded_query(load_fixture(fixture_path(FIXTURES, wrapper, case)))


def required(call: Callable[..., Any]) -> dict[str, Any]:
    """The arguments that ``call`` is not called without, each at a valid value."""
    return {
        name: REQUIRED[name]
        for name, parameter in inspect.signature(call).parameters.items()
        if parameter.default is parameter.empty
    }


@pytest.mark.parametrize(
    ("wrapper", "case", "call"),
    [
        (
            "get_users_by_usernames",
            "partial_errors",
            lambda: api.get_users_by_usernames(
                ["XDevelopers", "xippiosnouser01"], user_fields=TASK_USER_FIELDS
            ),
        ),
        (
            "get_posts_by_ids",
            "most_recent_three",
            lambda: api.get_posts_by_ids(RECENT, post_fields=TASK_POST_FIELDS),
        ),
        (
            "get_users_posts",
            "usda_ten",
            lambda: api.get_users_posts("61853389", max_results=10, post_fields=TASK_POST_FIELDS),
        ),
        (
            "get_posts_counts_all",
            "usda_by_day",
            lambda: api.get_posts_counts_all(
                "from:USDA", granularity=Granularity.DAY, start_time=START
            ),
        ),
        (
            "search_posts_recent",
            "usda_ten",
            lambda: api.search_posts_recent(
                "from:USDA", max_results=10, post_fields=TASK_POST_FIELDS
            ),
        ),
        (
            "search_posts_all",
            "usda_ten",
            lambda: api.search_posts_all("from:USDA", max_results=10, post_fields=TASK_POST_FIELDS),
        ),
        (
            "get_posts_counts_recent",
            "usda_by_day",
            lambda: api.get_posts_counts_recent("from:USDA", granularity=Granularity.DAY),
        ),
        (
            "get_lists_posts",
            "xdevelopers_list_ten",
            lambda: api.get_lists_posts(LIST_ID, max_results=10, post_fields=TASK_POST_FIELDS),
        ),
        (
            "get_lists_members",
            "xdevelopers_list_ten",
            lambda: api.get_lists_members(LIST_ID, max_results=10, user_fields=MEMBER_USER_FIELDS),
        ),
        (
            "get_usage",
            "seven_days",
            lambda: api.get_usage(days=7, usage_fields=list(UsageField)),
        ),
        (
            "get_users_by_ids",
            "three_accounts",
            lambda: api.get_users_by_ids(list(ACCOUNTS), user_fields=TASK_USER_FIELDS),
        ),
        (
            "get_users_owned_lists",
            "xdevelopers_ten",
            lambda: api.get_users_owned_lists(
                XDEVELOPERS, max_results=10, list_fields=list(ListField)
            ),
        ),
        (
            "get_lists_by_id",
            "xdevelopers_list",
            lambda: api.get_lists_by_id(LIST_ID, list_fields=list(ListField)),
        ),
        ("get_usage_credits", "balance", lambda: api.get_usage_credits()),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_a_wrapper_returns_the_page_with_the_time_it_arrived(
    replay_fixture: ReplayFixture,
    wrapper: str,
    case: str,
    call: Callable[[], Awaitable[Answer[BaseModel]]],
) -> None:
    """Each wrapper that a recording answers with a page, all but ``get_users_followed_lists``,
    returns core's ``Answer``: the model and the time of the one answer, which a task gives its
    ``meta`` (conventions §4)."""
    route = replay_fixture(wrapper, case)
    before = datetime.now(UTC)
    answer = await call()
    assert isinstance(answer, Answer)
    assert_time_between(answer.retrieved_at, before, datetime.now(UTC))
    assert answer.retrieved_at.utcoffset() == timedelta(0)
    assert type(answer.payload).__module__ == models.__name__
    assert route.call_count == 1


async def test_users_by_usernames_answered_in_the_guides_names(
    replay_fixture: ReplayFixture,
) -> None:
    """Without ``post.fields`` X answers ``most_recent_tweet_id``, ``tweet_count`` and
    ``includes.tweets``; the model reads them under the document's names."""
    route = replay_fixture("get_users_by_usernames", "three_accounts")
    page = (
        await api.get_users_by_usernames(
            ["XDevelopers", "USDA", "FAO"],
            user_fields=TASK_USER_FIELDS,
            expansions=[UserExpansion.MOST_RECENT_POST_ID],
        )
    ).payload
    assert sent_query(route) == recorded("get_users_by_usernames", "three_accounts")
    assert page.data is not None
    assert {user.id: user.username for user in page.data} == ACCOUNTS
    usda = next(user for user in page.data if user.username == "USDA")
    assert usda.name == "Dept. of Agriculture"
    assert usda.description == DESCRIPTION
    assert usda.verified_type == "government"
    assert usda.protected is False
    assert usda.created_at == datetime(2009, 7, 31, 19, 29, 19, tzinfo=UTC)
    assert usda.public_metrics is not None
    assert usda.public_metrics.post_count == 25727
    assert usda.most_recent_post_id == "2115806101480337475"
    assert page.includes is not None
    assert page.includes.posts is not None
    assert {post.id for post in page.includes.posts} == {
        user.most_recent_post_id for user in page.data
    }
    assert {post.text for post in page.includes.posts} == {TEXT}
    assert page.errors is None
    assert GetUsersByUsernamesResponse.model_validate(page.dump_upstream()) == page


async def test_users_by_usernames_answered_in_the_documents_names(
    replay_fixture: ReplayFixture,
) -> None:
    """With ``post.fields`` X answers ``most_recent_post_id``, ``post_count`` and
    ``includes.posts``: the same values as the guides' spelling gave."""
    route = replay_fixture("get_users_by_usernames", "xdevelopers_post_fields")
    page = (
        await api.get_users_by_usernames(
            ["XDevelopers"],
            user_fields=TASK_USER_FIELDS,
            expansions=[UserExpansion.MOST_RECENT_POST_ID],
            post_fields=TASK_POST_FIELDS,
        )
    ).payload
    assert sent_query(route) == recorded("get_users_by_usernames", "xdevelopers_post_fields")
    assert page.data is not None
    (user,) = page.data
    assert user.public_metrics is not None
    assert user.public_metrics.post_count == 4396
    assert user.most_recent_post_id == "2128640866881318977"
    assert page.includes is not None
    assert page.includes.posts is not None
    (post,) = page.includes.posts
    assert post.id == user.most_recent_post_id
    assert post.public_metrics is not None
    assert post.public_metrics.repost_count == 0
    assert post.lang == "qme"
    assert (post.author_id, post.in_reply_to_user_id) == ("2244994945", "1716450569358098432")
    assert GetUsersByUsernamesResponse.model_validate(page.dump_upstream()) == page


async def test_users_by_usernames_partial_errors(replay_fixture: ReplayFixture) -> None:
    """A username X does not find is a problem beside the users found, in an HTTP 200."""
    route = replay_fixture("get_users_by_usernames", "partial_errors")
    page = (
        await api.get_users_by_usernames(
            ["XDevelopers", "xippiosnouser01"], user_fields=TASK_USER_FIELDS
        )
    ).payload
    assert sent_query(route) == recorded("get_users_by_usernames", "partial_errors")
    assert page.data is not None
    assert [user.username for user in page.data] == ["XDevelopers"]
    assert page.errors is not None
    (problem,) = page.errors
    assert problem.type == "https://api.x.com/2/problems/resource-not-found"
    assert problem.title == "Not Found Error"
    assert (problem.parameter, problem.value, problem.resource_type) == (
        "usernames",
        "xippiosnouser01",
        "user",
    )
    assert GetUsersByUsernamesResponse.model_validate(page.dump_upstream()) == page


async def test_users_by_usernames_wrong_key(replay_fixture: ReplayFixture) -> None:
    """X's 401 to a wrong key reaches the caller as ``AuthError``."""
    route = replay_fixture("get_users_by_usernames", "wrong_key")
    with pytest.raises(AuthError) as raised:
        await api.get_users_by_usernames(["XDevelopers"])
    assert raised.value.status == 401
    assert "GET /2/users/by" in str(raised.value)
    assert route.call_count == 1


async def test_users_by_usernames_refuses_a_long_username(replay_fixture: ReplayFixture) -> None:
    """Over 15 characters is refused before the call; X answered it with HTTP 400."""
    route = replay_fixture("get_users_by_usernames", "username_too_long")
    with pytest.raises(InvalidRequestError, match="does not match"):
        await api.get_users_by_usernames(["XDevelopers", "xippiosnosuchuser0001"])
    assert route.call_count == 0


async def test_posts_by_ids(replay_fixture: ReplayFixture) -> None:
    """With ``post.fields`` and no expansion X answers the three Posts alone, in the
    document's names (``edit_history_post_ids``, ``repost_count``), each with its author, a quote
    with its reference by id, and no ``includes``."""
    route = replay_fixture("get_posts_by_ids", "most_recent_three")
    page = (await api.get_posts_by_ids(RECENT, post_fields=TASK_POST_FIELDS)).payload
    assert sent_query(route) == recorded("get_posts_by_ids", "most_recent_three")
    assert "expansions" not in sent_query(route)
    assert page.data is not None
    assert [post.id for post in page.data] == RECENT
    first = page.data[0]
    assert first.created_at == datetime(2026, 10, 27, 0, 37, 6, tzinfo=UTC)
    assert first.conversation_id == first.id
    assert [post.author_id for post in page.data] == ["2244994945", "61853389", "19649135"]
    assert first.referenced_posts == [
        PostReferencedPost(id="2114868620933333409", type=ReferencedPostType.QUOTED)
    ]
    assert page.data[1].referenced_posts is None
    assert page.includes is None
    assert page.errors is None
    assert page.data[1].edit_history_post_ids == ["2115805884466995409", "2115806101480337475"]
    assert page.data[1].public_metrics is not None
    assert page.data[1].public_metrics.repost_count == 18
    assert {post.text for post in page.data} == {TEXT}
    assert page.meta is not None
    assert page.meta.result_count == 3
    assert GetPostsByIdsResponse.model_validate(page.dump_upstream()) == page


@pytest.mark.parametrize(
    ("case", "user_id", "count", "fields"),
    [
        ("xdevelopers_ten", "2244994945", 10, EARLIER_POST_FIELDS),
        ("usda_ten", "61853389", 7, TASK_POST_FIELDS),
        ("fao_ten", "19649135", 10, EARLIER_POST_FIELDS),
    ],
)
async def test_users_posts(
    replay_fixture: ReplayFixture, case: str, user_id: str, count: int, fields: list[PostField]
) -> None:
    """Ten posts asked for each account; @USDA's page held seven and a ``next_token``."""
    route = replay_fixture("get_users_posts", case)
    page = (await api.get_users_posts(user_id, max_results=10, post_fields=fields)).payload
    assert sent_query(route) == recorded("get_users_posts", case)
    assert httpx.URL(sent_urls(route)[-1]).path == f"/2/users/{user_id}/tweets"
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == count
    assert page.meta.newest_id == page.data[0].id
    assert page.meta.oldest_id == page.data[-1].id
    assert page.meta.next_token
    times = [post.created_at for post in page.data if post.created_at is not None]
    assert len(times) == count
    assert times == sorted(times, reverse=True), "newest first"
    assert all(post.public_metrics is not None and post.lang for post in page.data)
    assert {post.text for post in page.data} == {TEXT}
    assert GetUsersPostsResponse.model_validate(page.dump_upstream()) == page


async def test_users_posts_of_a_hundred_with_the_four_fields(
    replay_fixture: ReplayFixture,
) -> None:
    """A page of 100 posts of @XDevelopers' with the four fields of
    https://github.com/xippios/sdk-x/issues/24: each post its author, each reply the user that it
    answers, each reference its type and id, a repost's type ``reposted`` read and dumped as X
    sends it, and the long posts their whole text in ``note_post``, rewritten
    (https://github.com/xippios/sdk-x/issues/95)."""
    route = replay_fixture("get_users_posts", "xdevelopers_hundred")
    page = (
        await api.get_users_posts("2244994945", max_results=100, post_fields=TASK_POST_FIELDS)
    ).payload
    assert sent_query(route) == recorded("get_users_posts", "xdevelopers_hundred")
    assert page.data is not None
    assert len(page.data) == 100
    assert {post.author_id for post in page.data} == {"2244994945"}
    replies = [post for post in page.data if post.in_reply_to_user_id]
    assert len(replies) == 29
    types = [ref.type for post in page.data for ref in post.referenced_posts or []]
    assert types.count(ReferencedPostType.REPOSTED) == 58
    assert types.count(ReferencedPostType.REPLIED_TO) == 29
    assert types.count(ReferencedPostType.QUOTED) == 5
    assert ReferencedPostType.RETWEETED not in types
    long_posts = [post for post in page.data if post.note_post is not None]
    assert len(long_posts) == 2
    assert all(post.note_post and post.note_post.text == TEXT for post in long_posts)
    dumped = page.dump_upstream()
    sent = json.loads(
        load_fixture(fixture_path(FIXTURES, "get_users_posts", "xdevelopers_hundred")).response.body
    )
    assert [
        ref["type"] for post in dumped["data"] for ref in post.get("referenced_posts") or []
    ] == [ref["type"] for post in sent["data"] for ref in post.get("referenced_posts") or []]
    assert GetUsersPostsResponse.model_validate(dumped) == page


async def test_users_posts_second_page(replay_fixture: ReplayFixture) -> None:
    """``pagination_token`` leads to the ten posts before and goes out as X sent it, and the
    page holds a ``previous_token`` back (https://github.com/xippios/sdk-x/issues/31)."""
    first = load_fixture(fixture_path(FIXTURES, "get_users_posts", "usda_ten"))
    meta = GetUsersPostsResponse.model_validate_json(first.response.body).meta
    assert meta is not None
    assert meta.next_token is not None
    assert meta.oldest_id is not None
    route = replay_fixture("get_users_posts", "usda_ten_page_2")
    page = (
        await api.get_users_posts(
            "61853389",
            max_results=10,
            pagination_token=meta.next_token,
            post_fields=TASK_POST_FIELDS,
        )
    ).payload
    sent = sent_query(route)
    assert sent == recorded("get_users_posts", "usda_ten_page_2")
    assert sent["pagination_token"] == meta.next_token
    assert page.data is not None
    assert len(page.data) == 10
    assert all(int(post.id) < int(meta.oldest_id) for post in page.data)
    assert page.meta is not None
    assert page.meta.previous_token
    assert page.meta.next_token


def test_a_repost_reads_as_x_sends_it() -> None:
    """X's ``reposted`` is a value of its own beside the document's ``retweeted``, read and
    dumped as X sends it, since a package converts no value of upstream's data (sdk-core
    conventions §3; ``docs/upstream/OBSERVED.md``, "A repost is referenced as reposted";
    https://github.com/xippios/sdk-x/issues/95). Any other value is refused.

    ``{"id": "1", "type": ...}`` is an input of the test, not an answer from X.
    """
    assert ReferencedPostType("reposted") is ReferencedPostType.REPOSTED
    assert ReferencedPostType("retweeted") is ReferencedPostType.RETWEETED
    for sent in ("reposted", "retweeted"):
        reference = PostReferencedPost.model_validate({"id": "1", "type": sent})
        assert reference.dump_upstream() == {"id": "1", "type": sent}
    with pytest.raises(ValueError, match="type"):
        PostReferencedPost.model_validate({"id": "1", "type": "liked"})


async def test_users_posts_without_replies_and_reposts(replay_fixture: ReplayFixture) -> None:
    """``exclude=replies,retweets``: @USDA's own posts alone, seven where ten were asked for and a
    ``next_token``, none a reply and none referencing a post, where the page without ``exclude``
    held a repost among the same days (https://github.com/xippios/sdk-x/issues/25)."""
    route = replay_fixture("get_users_posts", "usda_originals_ten")
    page = (
        await api.get_users_posts(
            "61853389",
            max_results=10,
            exclude=[Exclude.REPLIES, Exclude.RETWEETS],
            post_fields=TASK_POST_FIELDS,
        )
    ).payload
    assert sent_query(route) == recorded("get_users_posts", "usda_originals_ten")
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 7
    assert page.meta.next_token
    assert {post.author_id for post in page.data} == {"61853389"}
    assert {(post.in_reply_to_user_id, post.referenced_posts) for post in page.data} == {
        (None, None)
    }
    assert {post.text for post in page.data} == {TEXT}
    everything = load_fixture(fixture_path(FIXTURES, "get_users_posts", "usda_ten"))
    every = GetUsersPostsResponse.model_validate_json(everything.response.body).data
    assert every is not None
    reposts = {post.id for post in every if post.referenced_posts}
    assert reposts
    assert reposts.isdisjoint(post.id for post in page.data)
    assert GetUsersPostsResponse.model_validate(page.dump_upstream()) == page


async def test_users_posts_sends_the_documents_names(replay_fixture: ReplayFixture) -> None:
    """``since_id``, ``until_id`` and ``exclude`` go out under the document's names, ``exclude``
    comma-separated, beside the times, and a ``since_id`` below ``until_id`` by number goes out
    though it is not below it as text (https://github.com/xippios/sdk-x/issues/25).

    The answer is the recorded page of another request, and the test asserts what was sent
    alone (conventions §10, kind 3)."""
    route = replay_fixture("get_users_posts", "usda_ten")
    await api.get_users_posts(
        "61853389",
        max_results=10,
        start_time=datetime(2026, 12, 1, tzinfo=UTC),
        since_id="9",
        until_id="10",
        exclude=[Exclude.RETWEETS, Exclude.REPLIES],
    )
    assert sent_query(route) == {
        "max_results": "10",
        "start_time": "2026-12-01T00:00:00Z",
        "since_id": "9",
        "until_id": "10",
        "exclude": "retweets,replies",
    }


async def test_users_posts_unknown_id(replay_fixture: ReplayFixture) -> None:
    """An id without a User is an HTTP 200 with a problem and no ``data``: the page."""
    route = replay_fixture("get_users_posts", "unknown_id")
    page = (
        await api.get_users_posts(
            "9000000000000000000", max_results=10, post_fields=TASK_POST_FIELDS
        )
    ).payload
    assert sent_query(route) == recorded("get_users_posts", "unknown_id")
    assert page.data is None
    assert page.errors is not None
    (problem,) = page.errors
    assert problem.type.endswith("/resource-not-found")
    assert (problem.parameter, problem.resource_id) == ("id", "9000000000000000000")


async def test_posts_counts_all_by_day(replay_fixture: ReplayFixture) -> None:
    """The first page: the 31 days up to the request, oldest first, the newest bucket
    ending shortly before the time of the request; ``tweet_count`` read as
    ``post_count``, the total the sum of the page's buckets."""
    route = replay_fixture("get_posts_counts_all", "usda_by_day")
    page = (
        await api.get_posts_counts_all("from:USDA", granularity=Granularity.DAY, start_time=START)
    ).payload
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_by_day")
    assert page.data is not None
    assert len(page.data) == 31
    *days, today = page.data
    assert all(bucket.end - bucket.start == timedelta(days=1) for bucket in days)
    assert [b.start for b in page.data] == sorted(b.start for b in page.data)
    assert today.start == datetime(2026, 10, 29, tzinfo=UTC)
    assert today.start < today.end < datetime(2026, 10, 30, tzinfo=UTC)
    assert page.meta is not None
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data) == 218
    assert page.meta.next_token
    assert GetPostsCountsAllResponse.model_validate(page.dump_upstream()) == page


async def test_posts_counts_all_second_page(replay_fixture: ReplayFixture) -> None:
    """``next_token`` leads to the hours before the first page, to ``start_time``, and goes out
    as X sent it: X's cursors are data (``_client.py``)."""
    first = load_fixture(fixture_path(FIXTURES, "get_posts_counts_all", "usda_by_hour"))
    token = GetPostsCountsAllResponse.model_validate_json(first.response.body).meta
    assert token is not None
    assert token.next_token is not None
    start = datetime(2026, 10, 25, tzinfo=UTC)
    route = replay_fixture("get_posts_counts_all", "usda_by_hour_page_2")
    page = (
        await api.get_posts_counts_all(
            "from:USDA", granularity=Granularity.HOUR, start_time=start, next_token=token.next_token
        )
    ).payload
    sent = sent_query(route)
    assert sent == recorded("get_posts_counts_all", "usda_by_hour_page_2")
    assert sent["next_token"] == token.next_token
    assert page.data is not None
    assert len(page.data) == 228
    assert page.data[0].start == start
    assert page.data[-1].end == datetime(2026, 11, 3, 12, tzinfo=UTC)
    assert page.meta is not None
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data)


async def test_posts_counts_all_originals(replay_fixture: ReplayFixture) -> None:
    """Without reposts and replies fewer posts count over the same 31 days."""
    route = replay_fixture("get_posts_counts_all", "usda_originals_by_day")
    page = (
        await api.get_posts_counts_all(
            "from:USDA -is:retweet -is:reply", granularity=Granularity.DAY, start_time=START
        )
    ).payload
    assert sent_query(route) == recorded("get_posts_counts_all", "usda_originals_by_day")
    assert page.meta is not None
    assert page.meta.total_post_count == 67


@pytest.mark.parametrize(
    ("wrapper", "call"),
    [
        ("get_posts_counts_all", api.get_posts_counts_all),
        ("get_posts_counts_recent", api.get_posts_counts_recent),
    ],
)
async def test_posts_counts_send_the_ids_under_the_documents_names(
    replay_fixture: ReplayFixture, wrapper: str, call: Callable[..., Awaitable[Any]]
) -> None:
    """``since_id`` and ``until_id`` go out as given, beside ``start_time`` and ``end_time``, of
    which the document forbids neither for the counts (https://github.com/xippios/sdk-x/issues/25).

    The answer is the recorded daily page, and the test asserts what was sent alone
    (conventions §10, kind 3)."""
    route = replay_fixture(wrapper, "usda_by_day")
    await call(
        "from:USDA",
        start_time=datetime(2026, 12, 1, tzinfo=UTC),
        end_time=datetime(2026, 12, 3, tzinfo=UTC),
        since_id="2127441407615058272",
        until_id="2128575426490441855",
    )
    assert sent_query(route) == {
        "query": "from:USDA",
        "start_time": "2026-12-01T00:00:00Z",
        "end_time": "2026-12-03T00:00:00Z",
        "since_id": "2127441407615058272",
        "until_id": "2128575426490441855",
    }


async def test_posts_counts_all_since_a_post(replay_fixture: ReplayFixture) -> None:
    """``since_id``, the newest post of the search recorded before, and no ``start_time``: the
    hours from that post's own creation time, to the second, to ten seconds before X answered,
    in one page, the first counting the post itself (``docs/upstream/OBSERVED.md``, "Archive
    counts since a post count the post itself")."""
    first = load_fixture(fixture_path(FIXTURES, "search_posts_recent", "usda_ten"))
    search = SearchPostsRecentResponse.model_validate_json(first.response.body)
    assert search.meta is not None
    assert search.data is not None
    (newest,) = [post for post in search.data if post.id == search.meta.newest_id]
    route = replay_fixture("get_posts_counts_all", "usda_since_newest")
    page = (
        await api.get_posts_counts_all(
            "from:USDA", granularity=Granularity.HOUR, since_id=newest.id
        )
    ).payload
    sent = sent_query(route)
    assert sent == recorded("get_posts_counts_all", "usda_since_newest")
    assert sent["since_id"] == newest.id
    assert page.data is not None
    assert len(page.data) == 20
    assert page.data[0].start == newest.created_at
    assert page.data[0].end == datetime(2026, 12, 3, 20, tzinfo=UTC)
    assert page.data[-1].end == datetime(2026, 12, 4, 14, 33, 53, tzinfo=UTC)
    assert [bucket.post_count for bucket in page.data] == [1] + [0] * 19
    assert page.meta is not None
    assert page.meta.total_post_count == 1
    assert page.meta.next_token is None


async def test_posts_counts_all_refuses_an_unknown_granularity(
    replay_fixture: ReplayFixture,
) -> None:
    """``week`` is refused before the call; X answered it with HTTP 400."""
    route = replay_fixture("get_posts_counts_all", "granularity_week")
    with pytest.raises(InvalidRequestError, match="minute, hour, day"):
        await api.get_posts_counts_all("from:USDA", granularity="week")  # type: ignore[arg-type]
    assert route.call_count == 0


async def test_search_posts_recent(replay_fixture: ReplayFixture) -> None:
    """Ten @USDA posts, newest first, the page's ids in ``meta`` and a ``next_token``; an
    edited post's earlier version is a post of its own, with the same edit history."""
    route = replay_fixture("search_posts_recent", "usda_ten")
    page = (
        await api.search_posts_recent("from:USDA", max_results=10, post_fields=TASK_POST_FIELDS)
    ).payload
    assert sent_query(route) == recorded("search_posts_recent", "usda_ten")
    assert httpx.URL(sent_urls(route)[-1]).path == "/2/tweets/search/recent"
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 10
    assert page.meta.newest_id == page.data[0].id
    assert page.meta.oldest_id == page.data[-1].id
    assert page.meta.next_token
    times = [post.created_at for post in page.data if post.created_at is not None]
    assert times == sorted(times, reverse=True), "newest first"
    assert {post.text for post in page.data} == {TEXT}
    edited = {post.id: post.edit_history_post_ids for post in page.data}
    versions = ["2128530567272464417", "2128530701696082035", "2128530893597811094"]
    assert [edited[version] for version in versions] == [versions] * 3
    assert page.data[0].public_metrics is not None
    assert page.data[0].public_metrics.repost_count == 7
    assert page.includes is None
    assert page.errors is None
    assert SearchPostsRecentResponse.model_validate(page.dump_upstream()) == page


async def test_search_posts_recent_second_page(replay_fixture: ReplayFixture) -> None:
    """``next_token`` leads to the ten posts before and goes out as X sent it."""
    first = load_fixture(fixture_path(FIXTURES, "search_posts_recent", "usda_ten"))
    meta = SearchPostsRecentResponse.model_validate_json(first.response.body).meta
    assert meta is not None
    assert meta.next_token is not None
    assert meta.oldest_id is not None
    route = replay_fixture("search_posts_recent", "usda_ten_page_2")
    page = (
        await api.search_posts_recent(
            "from:USDA", max_results=10, post_fields=TASK_POST_FIELDS, next_token=meta.next_token
        )
    ).payload
    sent = sent_query(route)
    assert sent == recorded("search_posts_recent", "usda_ten_page_2")
    assert sent["next_token"] == meta.next_token
    assert page.data is not None
    assert len(page.data) == 10
    assert all(int(post.id) < int(meta.oldest_id) for post in page.data)
    assert page.meta is not None
    assert page.meta.next_token


async def test_search_posts_recent_since_a_post_by_relevancy(
    replay_fixture: ReplayFixture,
) -> None:
    """``since_id``, the newest post of the search recorded before, with
    ``sort_order=relevancy``: @USDA posted nothing after it, and the post itself is left out, an
    HTTP 200 with a count of 0 and no ``data`` (https://github.com/xippios/sdk-x/issues/25)."""
    first = load_fixture(fixture_path(FIXTURES, "search_posts_recent", "usda_ten"))
    meta = SearchPostsRecentResponse.model_validate_json(first.response.body).meta
    assert meta is not None
    assert meta.newest_id is not None
    route = replay_fixture("search_posts_recent", "usda_since_by_relevancy")
    page = (
        await api.search_posts_recent(
            "from:USDA",
            max_results=10,
            since_id=meta.newest_id,
            sort_order=SortOrder.RELEVANCY,
            post_fields=TASK_POST_FIELDS,
        )
    ).payload
    sent = sent_query(route)
    assert sent == recorded("search_posts_recent", "usda_since_by_relevancy")
    assert (sent["since_id"], sent["sort_order"]) == (meta.newest_id, "relevancy")
    assert page.data is None
    assert page.errors is None
    assert page.meta is not None
    assert page.meta.result_count == 0
    assert page.meta.next_token is None


async def test_search_posts_recent_sends_the_documents_names(
    replay_fixture: ReplayFixture,
) -> None:
    """The parameters no recording sent go out under the document's names and forms.

    The answer is the recorded page of another query, and the test asserts what was sent
    alone (conventions §10, kind 3)."""
    route = replay_fixture("search_posts_recent", "usda_ten")
    await api.search_posts_recent(
        "from:USDA -is:retweet -is:reply",
        max_results=100,
        pagination_token="page-2",
        start_time=datetime(2026, 10, 27, tzinfo=UTC),
        until_id="2115854906124861473",
        sort_order=SortOrder.RELEVANCY,
        expansions=[PostExpansion.AUTHOR_ID],
        user_fields=[UserField.CREATED_AT],
    )
    assert sent_query(route) == {
        "query": "from:USDA -is:retweet -is:reply",
        "max_results": "100",
        "pagination_token": "page-2",
        "start_time": "2026-10-27T00:00:00Z",
        "until_id": "2115854906124861473",
        "sort_order": "relevancy",
        "expansions": "author_id",
        "user.fields": "created_at",
    }


async def test_search_posts_recent_conversation(replay_fixture: ReplayFixture) -> None:
    """A conversation of @USDA's: the posts whose ``conversation_id`` is the id of the post
    that started it, that post among them, newest first; the replies' text rewritten, their
    ids, times and metrics as sent (https://github.com/xippios/sdk-x/pull/8). Each post names
    its author, and each reply the user and the post that it answers, one of them quoting it
    too (https://github.com/xippios/sdk-x/issues/24)."""
    root = CONVERSATION
    route = replay_fixture("search_posts_recent", "usda_conversation")
    page = (
        await api.search_posts_recent(
            f"conversation_id:{root}", max_results=10, post_fields=TASK_POST_FIELDS
        )
    ).payload
    assert sent_query(route) == recorded("search_posts_recent", "usda_conversation")
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 4
    assert {post.conversation_id for post in page.data} == {root}
    assert page.data[-1].id == page.meta.oldest_id == root
    times = [post.created_at for post in page.data if post.created_at is not None]
    assert times == sorted(times, reverse=True), "newest first"
    assert {post.text for post in page.data} == {TEXT}
    assert page.data[-1].public_metrics is not None
    assert page.data[-1].public_metrics.reply_count == 2
    assert page.meta.next_token is None
    assert all(post.author_id for post in page.data)
    assert page.data[-1].author_id == "61853389"
    assert (page.data[-1].in_reply_to_user_id, page.data[-1].referenced_posts) == (None, None)
    replies = page.data[:-1]
    assert all(post.in_reply_to_user_id for post in replies)
    assert all(
        ReferencedPostType.REPLIED_TO in {ref.type for ref in post.referenced_posts or []}
        for post in replies
    )
    assert page.data[1].referenced_posts == [
        PostReferencedPost(id=root, type=ReferencedPostType.QUOTED),
        PostReferencedPost(id=root, type=ReferencedPostType.REPLIED_TO),
    ]
    assert page.includes is None
    assert SearchPostsRecentResponse.model_validate(page.dump_upstream()) == page


async def test_search_posts_recent_refused_query(replay_fixture: ReplayFixture) -> None:
    """A query X cannot parse is its HTTP 400, ``InvalidRequestError`` with its words."""
    route = replay_fixture("search_posts_recent", "unbalanced_parenthesis")
    with pytest.raises(InvalidRequestError, match="mismatched input") as raised:
        await api.search_posts_recent("(from:USDA")
    assert "HTTP 400 from GET /2/tweets/search/recent" in str(raised.value)
    assert sent_query(route) == recorded("search_posts_recent", "unbalanced_parenthesis")
    assert route.call_count == 1


async def test_search_posts_all(replay_fixture: ReplayFixture) -> None:
    """Ten @USDA posts of the archive, newest first, in the document's names, the page's ids in
    ``meta`` and a ``next_token``: four of them reposts, one a quote and three long, each with its
    ``note_post`` (https://github.com/xippios/sdk-x/issues/39)."""
    route = replay_fixture("search_posts_all", "usda_ten")
    page = (
        await api.search_posts_all("from:USDA", max_results=10, post_fields=TASK_POST_FIELDS)
    ).payload
    assert sent_query(route) == recorded("search_posts_all", "usda_ten")
    assert httpx.URL(sent_urls(route)[-1]).path == "/2/tweets/search/all"
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 10
    assert page.meta.newest_id == page.data[0].id
    assert page.meta.oldest_id == page.data[-1].id
    assert page.meta.next_token
    times = [post.created_at for post in page.data if post.created_at is not None]
    assert len(times) == 10
    assert times == sorted(times, reverse=True), "newest first"
    assert {post.text for post in page.data} == {TEXT}
    assert {post.author_id for post in page.data} == {"61853389"}
    kinds = [ref.type for post in page.data for ref in post.referenced_posts or []]
    assert sorted(kinds) == ["quoted", *["reposted"] * 4]
    assert [post.note_post.text for post in page.data if post.note_post] == [TEXT] * 3
    assert page.includes is None
    assert page.errors is None
    assert SearchPostsAllResponse.model_validate(page.dump_upstream()) == page


async def test_search_posts_all_second_page(replay_fixture: ReplayFixture) -> None:
    """``next_token`` leads to the ten posts before and goes out as X sent it."""
    first = load_fixture(fixture_path(FIXTURES, "search_posts_all", "usda_ten"))
    meta = SearchPostsAllResponse.model_validate_json(first.response.body).meta
    assert meta is not None
    assert meta.next_token is not None
    assert meta.oldest_id is not None
    route = replay_fixture("search_posts_all", "usda_ten_page_2")
    page = (
        await api.search_posts_all(
            "from:USDA", max_results=10, post_fields=TASK_POST_FIELDS, next_token=meta.next_token
        )
    ).payload
    sent = sent_query(route)
    assert sent == recorded("search_posts_all", "usda_ten_page_2")
    assert sent["next_token"] == meta.next_token
    assert page.data is not None
    assert len(page.data) == 10
    assert all(int(post.id) < int(meta.oldest_id) for post in page.data)
    assert page.meta is not None
    assert page.meta.next_token


async def test_search_posts_all_without_a_match(replay_fixture: ReplayFixture) -> None:
    """Two days of October on which @USDA posted nothing, as the recorded counts by day have it:
    an HTTP 200 with a count of 0 and no ``data``, months before the recent search begins."""
    start, end = datetime(2026, 10, 3, tzinfo=UTC), datetime(2026, 10, 5, tzinfo=UTC)
    counts = load_fixture(fixture_path(FIXTURES, "get_posts_counts_all", "usda_by_day"))
    days = GetPostsCountsAllResponse.model_validate_json(counts.response.body).data
    assert days is not None
    assert [day.post_count for day in days if start <= day.start < end] == [0, 0]
    route = replay_fixture("search_posts_all", "usda_none")
    page = (
        await api.search_posts_all(
            "from:USDA",
            max_results=10,
            start_time=start,
            end_time=end,
            post_fields=TASK_POST_FIELDS,
        )
    ).payload
    assert sent_query(route) == recorded("search_posts_all", "usda_none")
    assert page.data is None
    assert page.errors is None
    assert page.meta is not None
    assert (page.meta.result_count, page.meta.next_token) == (0, None)


async def test_search_posts_all_refused_query(replay_fixture: ReplayFixture) -> None:
    """A query X cannot parse is its HTTP 400, as the recent search answers it."""
    route = replay_fixture("search_posts_all", "unbalanced_parenthesis")
    with pytest.raises(InvalidRequestError, match="mismatched input") as raised:
        await api.search_posts_all("(from:USDA")
    assert "HTTP 400 from GET /2/tweets/search/all" in str(raised.value)
    assert sent_query(route) == recorded("search_posts_all", "unbalanced_parenthesis")
    assert route.call_count == 1


async def test_search_posts_all_sends_the_documents_names(
    replay_fixture: ReplayFixture,
) -> None:
    """Every parameter goes out under the document's names and forms, and a page takes up to 500
    posts where the recent search takes 100 (https://github.com/xippios/sdk-x/issues/39).

    The answer is the recorded page of another query, and the test asserts what was sent alone
    (conventions §10, kind 3)."""
    route = replay_fixture("search_posts_all", "usda_ten")
    await api.search_posts_all(
        "from:USDA -is:retweet -is:reply",
        max_results=500,
        next_token="page-2",
        start_time=datetime(2026, 10, 3, tzinfo=UTC),
        until_id="2115854906124861473",
        sort_order=SortOrder.RELEVANCY,
        post_fields=[PostField.CREATED_AT, PostField.LANG],
        expansions=[PostExpansion.AUTHOR_ID],
        user_fields=[UserField.CREATED_AT],
    )
    assert sent_query(route) == {
        "query": "from:USDA -is:retweet -is:reply",
        "max_results": "500",
        "next_token": "page-2",
        "start_time": "2026-10-03T00:00:00Z",
        "until_id": "2115854906124861473",
        "sort_order": "relevancy",
        "post.fields": "created_at,lang",
        "expansions": "author_id",
        "user.fields": "created_at",
    }
    await api.search_posts_all(
        "from:USDA",
        pagination_token="page-2",
        end_time=datetime(2026, 10, 5, tzinfo=UTC),
        since_id="2115854906124861473",
    )
    assert sent_query(route) == {
        "query": "from:USDA",
        "pagination_token": "page-2",
        "end_time": "2026-10-05T00:00:00Z",
        "since_id": "2115854906124861473",
    }


async def test_posts_counts_recent_by_day(replay_fixture: ReplayFixture) -> None:
    """Eight buckets over the seven days up to the request, oldest first, the first and
    the last partial days; ``tweet_count`` read as ``post_count``, no ``next_token``."""
    route = replay_fixture("get_posts_counts_recent", "usda_by_day")
    page = (await api.get_posts_counts_recent("from:USDA", granularity=Granularity.DAY)).payload
    assert sent_query(route) == recorded("get_posts_counts_recent", "usda_by_day")
    assert page.data is not None
    assert len(page.data) == 8
    first, *days, last = page.data
    assert all(bucket.end - bucket.start == timedelta(days=1) for bucket in days)
    assert [b.start for b in page.data] == sorted(b.start for b in page.data)
    assert last.end - first.start == timedelta(days=7)
    assert first.end == datetime(2026, 10, 23, tzinfo=UTC)
    assert last.start == datetime(2026, 10, 29, tzinfo=UTC)
    assert page.meta is not None
    assert page.meta.total_post_count == sum(bucket.post_count for bucket in page.data) == 56
    assert page.meta.next_token is None
    assert GetPostsCountsRecentResponse.model_validate(page.dump_upstream()) == page


async def test_posts_counts_recent_refuses_an_unknown_granularity(
    replay_fixture: ReplayFixture,
) -> None:
    """``week`` is refused before the call; X answered it with HTTP 400."""
    route = replay_fixture("get_posts_counts_recent", "granularity_week")
    with pytest.raises(InvalidRequestError, match="minute, hour, day"):
        await api.get_posts_counts_recent("from:USDA", granularity="week")  # type: ignore[arg-type]
    assert route.call_count == 0


async def test_lists_posts(replay_fixture: ReplayFixture) -> None:
    """Nine posts of the List's members for ten asked, newest first, with a
    ``next_token``; their text rewritten."""
    route = replay_fixture("get_lists_posts", "xdevelopers_list_ten")
    page = (
        await api.get_lists_posts(LIST_ID, max_results=10, post_fields=TASK_POST_FIELDS)
    ).payload
    assert sent_query(route) == recorded("get_lists_posts", "xdevelopers_list_ten")
    assert httpx.URL(sent_urls(route)[-1]).path == f"/2/lists/{LIST_ID}/tweets"
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 9
    assert page.meta.next_token
    times = [post.created_at for post in page.data if post.created_at is not None]
    assert len(times) == 9
    assert times == sorted(times, reverse=True), "newest first"
    assert all(post.public_metrics is not None and post.lang for post in page.data)
    assert {post.text for post in page.data} == {TEXT}
    assert GetListsPostsResponse.model_validate(page.dump_upstream()) == page


async def test_lists_posts_unknown_id(replay_fixture: ReplayFixture) -> None:
    """A List id X does not find is an HTTP 200 with a problem and no ``data``: the page."""
    route = replay_fixture("get_lists_posts", "unknown_id")
    page = (await api.get_lists_posts("9000000000000000000", max_results=10)).payload
    assert sent_query(route) == recorded("get_lists_posts", "unknown_id")
    assert page.data is None
    assert page.errors is not None
    (problem,) = page.errors
    assert problem.type == "https://api.x.com/2/problems/resource-not-found"
    assert (problem.parameter, problem.resource_id, problem.resource_type) == (
        "id",
        "9000000000000000000",
        "list",
    )


async def test_lists_members(replay_fixture: ReplayFixture) -> None:
    """The List's eight members on one page; every member's free text rewritten, ids,
    times and metrics as sent, ``tweet_count`` read as ``post_count``."""
    route = replay_fixture("get_lists_members", "xdevelopers_list_ten")
    page = (
        await api.get_lists_members(LIST_ID, max_results=10, user_fields=MEMBER_USER_FIELDS)
    ).payload
    assert sent_query(route) == recorded("get_lists_members", "xdevelopers_list_ten")
    assert httpx.URL(sent_urls(route)[-1]).path == f"/2/lists/{LIST_ID}/members"
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 8
    assert page.meta.next_token is None
    assert {(user.username, user.name, user.location, user.description) for user in page.data} == {
        ("[username rewritten]", "[name rewritten]", "[location rewritten]", DESCRIPTION)
    }
    assert not set(ACCOUNTS) & {user.id for user in page.data}
    assert all(user.url is None for user in page.data)
    assert {user.verified_type for user in page.data} == {"government", "none"}
    member = next(user for user in page.data if user.id == "212304085")
    assert member.created_at == datetime(2010, 11, 5, 18, 13, 55, tzinfo=UTC)
    assert member.public_metrics is not None
    assert member.public_metrics.post_count == 17726
    assert GetListsMembersResponse.model_validate(page.dump_upstream()) == page


async def test_lists_members_unknown_id(replay_fixture: ReplayFixture) -> None:
    """The members of a List id X does not find are the page that its posts are: an HTTP 200 with
    a problem and no ``data``, which the wrapper returns as sent (ADR-0002, decision 1)."""
    route = replay_fixture("get_lists_members", "unknown_id")
    page = (
        await api.get_lists_members(UNKNOWN, max_results=1, user_fields=MEMBER_USER_FIELDS)
    ).payload
    assert sent_query(route) == recorded("get_lists_members", "unknown_id")
    assert page.data is None
    assert page.errors is not None
    (problem,) = page.errors
    assert problem.type == "https://api.x.com/2/problems/resource-not-found"
    assert (problem.parameter, problem.resource_id, problem.resource_type) == (
        "id",
        UNKNOWN,
        "list",
    )


async def test_lists_members_sends_the_documents_names(replay_fixture: ReplayFixture) -> None:
    """``pagination_token`` goes out as given, as ``sent_query`` shows it, the expansion and
    post fields under the document's names.

    The answer is the recorded page of another query, and the test asserts what was sent
    alone (conventions §10, kind 3)."""
    route = replay_fixture("get_lists_members", "xdevelopers_list_ten")
    await api.get_lists_members(
        LIST_ID,
        pagination_token="1710819323648428707",
        expansions=[UserExpansion.MOST_RECENT_POST_ID],
        post_fields=[PostField.CREATED_AT],
    )
    assert sent_query(route) == {
        "pagination_token": "1710819323648428707",
        "expansions": "most_recent_post_id",
        "post.fields": "created_at",
    }


async def test_lists_by_id(replay_fixture: ReplayFixture) -> None:
    """One List of @XDevelopers' with every ``list.fields`` value, an object in ``data`` and no
    list, its ``name`` and ``description`` rewritten and its id, time, counts and flag as sent; no
    ``owner_id``, which X sends only with the expansion
    (https://github.com/xippios/sdk-x/issues/40)."""
    route = replay_fixture("get_lists_by_id", "xdevelopers_list")
    answer = (await api.get_lists_by_id(LIST_ID, list_fields=list(ListField))).payload
    assert sent_query(route) == recorded("get_lists_by_id", "xdevelopers_list")
    assert httpx.URL(sent_urls(route)[-1]).path == f"/2/lists/{LIST_ID}"
    item = answer.data
    assert item is not None
    assert (item.id, item.name, item.description) == (LIST_ID, "[name rewritten]", DESCRIPTION)
    assert item.created_at == datetime(2016, 4, 1, 15, 10, 17, tzinfo=UTC)
    assert (item.member_count, item.follower_count, item.private) == (8, 307, False)
    assert item.owner_id is None
    assert answer.includes is None
    assert answer.errors is None
    assert GetListsByIdResponse.model_validate(answer.dump_upstream()) == answer


async def test_lists_by_id_unknown_id(replay_fixture: ReplayFixture) -> None:
    """A List id X does not find is an HTTP 200 with a problem and no ``data``, as for the List's
    posts and members, which the wrapper returns as sent (ADR-0002, decision 1)."""
    route = replay_fixture("get_lists_by_id", "unknown_id")
    answer = (await api.get_lists_by_id(UNKNOWN, list_fields=list(ListField))).payload
    assert sent_query(route) == recorded("get_lists_by_id", "unknown_id")
    assert answer.data is None
    assert answer.errors is not None
    (problem,) = answer.errors
    assert problem.type == "https://api.x.com/2/problems/resource-not-found"
    assert (problem.parameter, problem.resource_id, problem.resource_type) == (
        "id",
        UNKNOWN,
        "list",
    )


async def test_lists_by_id_sends_the_documents_names(replay_fixture: ReplayFixture) -> None:
    """The fields and the expansion go out under the document's names
    (https://github.com/xippios/sdk-x/issues/40).

    The answer is the recorded one without the expansion, and the test asserts what was sent
    alone (conventions §10, kind 3)."""
    route = replay_fixture("get_lists_by_id", "xdevelopers_list")
    await api.get_lists_by_id(
        LIST_ID,
        list_fields=list(ListField),
        expansions=[ListExpansion.OWNER_ID],
        user_fields=[UserField.CREATED_AT],
    )
    assert sent_query(route) == {
        "list.fields": "created_at,description,follower_count,id,member_count,name,private",
        "expansions": "owner_id",
        "user.fields": "created_at",
    }
    await api.get_lists_by_id(LIST_ID)
    assert sent_query(route) == {}


async def test_usage(replay_fixture: ReplayFixture) -> None:
    """The project's usage over seven days in the document's shape: the daily usage of the project
    and of each client app, its numbers digit strings on the wire, read as numbers."""
    route = replay_fixture("get_usage", "seven_days")
    answer = (await api.get_usage(days=7, usage_fields=list(UsageField))).payload
    assert sent_query(route) == recorded("get_usage", "seven_days")
    assert answer.errors is None
    usage = answer.data
    assert usage is not None
    assert usage.cap_reset_day == 29
    assert usage.project_cap == 3_000_000
    assert usage.project_usage == 458
    assert usage.project_id is not None
    assert usage.daily_project_usage is not None
    assert usage.daily_project_usage.project_id == usage.project_id
    assert usage.daily_project_usage.usage is not None
    (day,) = usage.daily_project_usage.usage
    assert (day.date.date(), day.usage) == (date(2026, 10, 29), 458)
    assert usage.daily_client_app_usage is not None
    assert [app.usage_result_count for app in usage.daily_client_app_usage] == [0, 1]
    assert usage.daily_client_app_usage[0].usage is None
    assert GetUsageResponse.model_validate(answer.dump_upstream()) == answer


async def test_usage_credits(replay_fixture: ReplayFixture) -> None:
    """The credit balance in the document's shape, its figures the recorder's invented ones that
    keep the document's sums: the free balance the sum of the grants, the total the prepaid and
    the free balance; each read as ``Decimal`` (https://github.com/xippios/sdk-x/issues/26)."""
    route = replay_fixture("get_usage_credits", "balance")
    answer = (await api.get_usage_credits()).payload
    assert sent_query(route) == {}
    assert httpx.URL(sent_urls(route)[-1]).path == "/2/usage/credits"
    assert answer.errors is None
    balance = answer.data
    assert balance is not None
    figures = [balance.total_balance, balance.prepaid_balance, balance.free_balance]
    assert all(isinstance(figure, Decimal) for figure in figures)
    assert balance.free_balance == sum(grant.amount for grant in balance.free_grants)
    assert balance.total_balance == balance.prepaid_balance + balance.free_balance
    assert all(grant.expires_at is not None for grant in balance.free_grants)
    assert GetUsageCreditsResponse.model_validate(answer.dump_upstream()) == answer


async def test_users_by_ids(replay_fixture: ReplayFixture) -> None:
    """The three accounts by id, in the order of the ids, with the tasks' user fields; their
    descriptions rewritten, their names, usernames, places and links as sent
    (https://github.com/xippios/sdk-x/issues/79)."""
    route = replay_fixture("get_users_by_ids", "three_accounts")
    page = (await api.get_users_by_ids(list(ACCOUNTS), user_fields=TASK_USER_FIELDS)).payload
    assert sent_query(route) == recorded("get_users_by_ids", "three_accounts")
    assert httpx.URL(sent_urls(route)[-1]).path == "/2/users"
    assert page.data is not None
    assert {user.id: user.username for user in page.data} == ACCOUNTS
    assert [user.id for user in page.data] == list(ACCOUNTS)
    assert {user.description for user in page.data} == {DESCRIPTION}
    assert all(user.public_metrics is not None and user.url for user in page.data)
    assert page.errors is None
    assert GetUsersByIdsResponse.model_validate(page.dump_upstream()) == page


async def test_users_owned_lists(replay_fixture: ReplayFixture) -> None:
    """The three Lists that @XDevelopers owns, the List fixtures' own among them, on one page,
    each with every ``list.fields`` value, its ``name`` and ``description`` rewritten and its ids,
    time, counts and flag as sent; no ``owner_id``, which X sends only with the expansion
    (https://github.com/xippios/sdk-x/issues/27)."""
    route = replay_fixture("get_users_owned_lists", "xdevelopers_ten")
    page = (
        await api.get_users_owned_lists(XDEVELOPERS, max_results=10, list_fields=list(ListField))
    ).payload
    assert sent_query(route) == recorded("get_users_owned_lists", "xdevelopers_ten")
    assert httpx.URL(sent_urls(route)[-1]).path == f"/2/users/{XDEVELOPERS}/owned_lists"
    assert page.data is not None
    assert page.meta is not None
    assert len(page.data) == page.meta.result_count == 3
    assert page.meta.next_token is None
    assert LIST_ID in {item.id for item in page.data}
    assert {(item.name, item.description) for item in page.data} == {
        ("[name rewritten]", DESCRIPTION)
    }
    assert all(item.created_at is not None for item in page.data)
    assert all(item.follower_count is not None and item.member_count for item in page.data)
    assert {item.private for item in page.data} == {False}
    assert {item.owner_id for item in page.data} == {None}
    assert GetUsersOwnedListsResponse.model_validate(page.dump_upstream()) == page


async def test_users_owned_lists_unknown_id(replay_fixture: ReplayFixture) -> None:
    """An id without a User is an HTTP 200 with a problem and no ``data``: the page."""
    route = replay_fixture("get_users_owned_lists", "unknown_id")
    page = (
        await api.get_users_owned_lists(UNKNOWN, max_results=10, list_fields=list(ListField))
    ).payload
    assert sent_query(route) == recorded("get_users_owned_lists", "unknown_id")
    assert page.data is None
    assert page.errors is not None
    (problem,) = page.errors
    assert problem.type == "https://api.x.com/2/problems/resource-not-found"
    assert (problem.parameter, problem.resource_id, problem.resource_type) == (
        "id",
        UNKNOWN,
        "user",
    )


async def test_users_followed_lists_is_refused(replay_fixture: ReplayFixture) -> None:
    """X's 403 to the Lists that @XDevelopers follows, ``client-not-enrolled``, reaches the caller
    as ``AuthError`` (https://github.com/xippios/sdk-x/issues/92)."""
    route = replay_fixture("get_users_followed_lists", "xdevelopers_five")
    with pytest.raises(AuthError) as raised:
        await api.get_users_followed_lists(XDEVELOPERS, max_results=5, list_fields=list(ListField))
    assert raised.value.status == 403
    assert f"GET /2/users/{XDEVELOPERS}/followed_lists" in str(raised.value)
    assert sent_query(route) == recorded("get_users_followed_lists", "xdevelopers_five")
    assert route.call_count == 1


@pytest.mark.parametrize(
    "call",
    [
        lambda: api.get_usage(days=0),
        lambda: api.get_usage(days=91),
        lambda: api.get_usage(usage_fields=[]),
        lambda: api.get_usage(usage_fields=[UsageField.PROJECT_ID, UsageField.PROJECT_ID]),
        lambda: api.get_users_by_usernames([]),
        lambda: api.get_users_by_usernames("USDA"),
        lambda: api.get_users_by_usernames([f"user{n}" for n in range(101)]),
        lambda: api.get_users_by_usernames(["@USDA"]),
        lambda: api.get_users_by_usernames([1]),  # type: ignore[list-item]
        lambda: api.get_users_by_usernames(["USDA"], user_fields=[UserField.URL, UserField.URL]),
        lambda: api.get_users_by_usernames(["USDA"], user_fields=["bio"]),  # type: ignore[list-item]
        lambda: api.get_users_by_usernames(["USDA"], expansions=[]),
        lambda: api.get_posts_by_ids(["not-an-id"]),
        lambda: api.get_posts_by_ids([None]),  # type: ignore[list-item]
        lambda: api.get_posts_by_ids([str(n) for n in range(101)]),
        lambda: api.get_users_posts("61853389", max_results=4),
        lambda: api.get_users_posts("61853389", max_results=101),
        lambda: api.get_users_posts("USDA"),
        lambda: api.get_users_posts("61853389", start_time=datetime(2026, 7, 31)),
        lambda: api.get_users_posts("61853389", pagination_token=""),
        lambda: api.get_users_posts("61853389", since_id="not-an-id"),
        lambda: api.get_users_posts("61853389", until_id="1" * 20),
        lambda: api.get_users_posts("61853389", since_id="5", until_id="5"),
        lambda: api.get_users_posts("61853389", since_id="10", until_id="9"),
        lambda: api.get_users_posts("61853389", exclude=[]),
        lambda: api.get_users_posts("61853389", exclude=[Exclude.REPLIES, Exclude.REPLIES]),
        lambda: api.get_users_posts("61853389", exclude=["quotes"]),  # type: ignore[list-item]
        lambda: api.get_posts_counts_all(""),
        lambda: api.get_posts_counts_all("x" * 4097),
        lambda: api.get_posts_counts_all("from:USDA", next_token="a", pagination_token="b"),
        lambda: api.get_posts_counts_all("from:USDA", since_id="not-an-id"),
        lambda: api.get_posts_counts_all("from:USDA", until_id="1" * 20),
        lambda: api.search_posts_recent(""),
        lambda: api.search_posts_recent("x" * 4097),
        lambda: api.search_posts_recent("from:USDA", max_results=9),
        lambda: api.search_posts_recent("from:USDA", max_results=101),
        lambda: api.search_posts_recent("from:USDA", next_token="a", pagination_token="b"),
        lambda: api.search_posts_recent("from:USDA", start_time=START, since_id="1"),
        lambda: api.search_posts_recent("from:USDA", end_time=START, until_id="1"),
        lambda: api.search_posts_recent("from:USDA", since_id="not-an-id"),
        lambda: api.search_posts_recent("from:USDA", until_id="1" * 20),
        lambda: api.search_posts_recent("from:USDA", sort_order="newest"),  # type: ignore[arg-type]
        lambda: api.search_posts_recent("from:USDA", start_time=datetime(2026, 10, 27)),
        lambda: api.search_posts_all(""),
        lambda: api.search_posts_all("x" * 4097),
        lambda: api.search_posts_all("from:USDA", max_results=9),
        lambda: api.search_posts_all("from:USDA", max_results=501),
        lambda: api.search_posts_all("from:USDA", next_token="a", pagination_token="b"),
        lambda: api.search_posts_all("from:USDA", start_time=START, since_id="1"),
        lambda: api.search_posts_all("from:USDA", end_time=START, until_id="1"),
        lambda: api.search_posts_all("from:USDA", since_id="not-an-id"),
        lambda: api.search_posts_all("from:USDA", until_id="1" * 20),
        lambda: api.search_posts_all("from:USDA", sort_order="newest"),  # type: ignore[arg-type]
        lambda: api.search_posts_all("from:USDA", start_time=datetime(2026, 10, 27)),
        lambda: api.get_posts_counts_recent(""),
        lambda: api.get_posts_counts_recent("x" * 4097),
        lambda: api.get_posts_counts_recent("from:USDA", next_token="a", pagination_token="b"),
        lambda: api.get_posts_counts_recent("from:USDA", since_id="not-an-id"),
        lambda: api.get_posts_counts_recent("from:USDA", until_id="1" * 20),
        lambda: api.get_lists_posts("not-a-list"),
        lambda: api.get_lists_posts("1" * 20),
        lambda: api.get_lists_posts(LIST_ID, max_results=0),
        lambda: api.get_lists_posts(LIST_ID, max_results=101),
        lambda: api.get_lists_posts(LIST_ID, pagination_token=""),
        lambda: api.get_lists_members("not-a-list"),
        lambda: api.get_lists_members(LIST_ID, max_results=0),
        lambda: api.get_lists_members(LIST_ID, max_results=101),
        lambda: api.get_lists_members(LIST_ID, user_fields=["bio"]),  # type: ignore[list-item]
        lambda: api.get_lists_by_id("not-a-list"),
        lambda: api.get_lists_by_id("1" * 20),
        lambda: api.get_lists_by_id(LIST_ID, list_fields=[]),
        lambda: api.get_lists_by_id(LIST_ID, list_fields=["owner_id"]),  # type: ignore[list-item]
        lambda: api.get_lists_by_id(LIST_ID, expansions=["pinned_post_id"]),  # type: ignore[list-item]
        lambda: api.get_lists_by_id(LIST_ID, user_fields=["bio"]),  # type: ignore[list-item]
        lambda: api.get_users_by_ids([]),
        lambda: api.get_users_by_ids("61853389"),
        lambda: api.get_users_by_ids([str(n) for n in range(101)]),
        lambda: api.get_users_by_ids(["USDA"]),
        lambda: api.get_users_by_ids(["1" * 20]),
        lambda: api.get_users_by_ids(["61853389"], user_fields=[UserField.URL, UserField.URL]),
        lambda: api.get_users_by_ids(["61853389"], expansions=[]),
        lambda: api.get_users_by_ids(["61853389"], post_fields=["bio"]),  # type: ignore[list-item]
        lambda: api.get_users_owned_lists("USDA"),
        lambda: api.get_users_owned_lists("1" * 20),
        lambda: api.get_users_owned_lists("2244994945", max_results=0),
        lambda: api.get_users_owned_lists("2244994945", max_results=101),
        lambda: api.get_users_owned_lists("2244994945", pagination_token=""),
        lambda: api.get_users_owned_lists("2244994945", list_fields=[]),
        lambda: api.get_users_owned_lists("2244994945", list_fields=["owner_id"]),  # type: ignore[list-item]
        lambda: api.get_users_owned_lists(
            "2244994945", expansions=[ListExpansion.OWNER_ID, ListExpansion.OWNER_ID]
        ),
        lambda: api.get_users_owned_lists("2244994945", user_fields=["bio"]),  # type: ignore[list-item]
        lambda: api.get_users_followed_lists("USDA"),
        lambda: api.get_users_followed_lists("2244994945", max_results=0),
        lambda: api.get_users_followed_lists("2244994945", max_results=101),
        lambda: api.get_users_followed_lists("2244994945", pagination_token=""),
        lambda: api.get_users_followed_lists(
            "2244994945", list_fields=[ListField.NAME, ListField.NAME]
        ),
        lambda: api.get_users_followed_lists("2244994945", expansions=["pinned_post_id"]),  # type: ignore[list-item]
    ],
)
async def test_values_outside_the_documents_bounds_are_refused_before_the_call(
    call: object,
) -> None:
    """Refused with ``InvalidRequestError``, whose last sentence says that nothing was sent
    (conventions §5); no route is mounted, so a request would fail."""
    with pytest.raises(InvalidRequestError, match=r"\. Nothing was sent\.$"):
        await call()  # type: ignore[operator]


REQUIRED: dict[str, Any] = {"usernames": ["USDA"], "ids": ["1"], "id": "1", "query": "from:USDA"}
"""A valid value of each argument without which a wrapper or a task is not called."""
CALLS: list[Callable[..., Any]] = [
    *(getattr(api, name) for name in api.__all__),
    *(getattr(tasks, f"{name}_async") for name in tasks.__all__),
]


def taking(test: Callable[[str, str], bool]) -> list[Any]:
    """Each wrapper's and each task's arguments that ``test`` picks by name and annotation."""
    return [
        pytest.param(call, name, id=f"{call.__name__}-{name}")
        for call in CALLS
        for name, parameter in inspect.signature(call).parameters.items()
        if test(name, str(parameter.annotation))
    ]


LISTS = taking(lambda _, kind: re.search(r"\b(Sequence|list)\[", kind) is not None)
TOKENS = taking(lambda name, _: name.endswith("_token"))


@pytest.mark.parametrize(("call", "name"), LISTS)
async def test_an_argument_that_is_no_list_is_refused_before_the_call(
    call: Callable[..., Any], name: str, respx_mock: respx.MockRouter
) -> None:
    """A value that is not iterable, a mapping, whose keys would be sent, and a generator,
    which ``meta.request`` would find spent (https://github.com/xippios/sdk-x/issues/69)."""
    sent = name.replace("_fields", ".fields")
    for value in (5, {"USDA": 1}, (item for item in ["USDA"])):
        with pytest.raises(InvalidRequestError) as raised:
            await call(**{**required(call), name: value})
        kind = type(value).__name__
        assert str(raised.value) == (
            f"{sent} is a list of values, not one {kind}. Nothing was sent."
        )
    assert not respx_mock.calls


@pytest.mark.parametrize(("call", "name"), TOKENS)
async def test_an_empty_paging_token_is_refused_before_the_call(
    call: Callable[..., Any], name: str, respx_mock: respx.MockRouter
) -> None:
    """X would bill the first page again (https://github.com/xippios/sdk-x/issues/69)."""
    with pytest.raises(InvalidRequestError) as raised:
        await call(**{**required(call), name: ""})
    assert str(raised.value) == f"{name} takes a non-empty string. Nothing was sent."
    assert not respx_mock.calls


def test_every_list_and_every_paging_token_is_held() -> None:
    """The two tests above read the arguments from the signatures: 38 lists of the wrappers, the
    two of ``get_users`` and of ``get_users_by_ids``, the one of ``get_posts`` and the ``exclude``
    of ``get_user_posts``, and the tokens of the nine wrappers that page, four of them under two
    names, and of the eight tasks that page."""
    assert len(LISTS) == 44
    assert len(TOKENS) == 21


def test_instant_is_rfc3339_in_utc() -> None:
    assert instant("start_time", START) == "2026-07-31T00:00:00Z"
    later = datetime(2026, 7, 31, 2, 0, tzinfo=timezone(timedelta(hours=2)))
    assert instant("start_time", later) == "2026-07-31T00:00:00Z"
    assert instant("end_time", START.replace(microsecond=250_000)) == "2026-07-31T00:00:00.250Z"


# The value sets of models.py against the document

UPSTREAM = Path(__file__).parents[1] / "docs" / "upstream"
DOCUMENT = json.loads((UPSTREAM / "openapi" / "openapi.json").read_text(encoding="utf-8"))
SCHEMAS = DOCUMENT["components"]["schemas"]


def shared(name: str) -> list[str]:
    """The values of a list parameter that the document's operations share."""
    return DOCUMENT["components"]["parameters"][name]["schema"]["items"]["enum"]  # type: ignore[no-any-return]


def own(path: str, name: str) -> list[str]:
    """The values of a parameter of one operation's own, or of each item of a list parameter."""
    parameters = DOCUMENT["paths"][path]["get"]["parameters"]
    (found,) = [parameter for parameter in parameters if parameter.get("name") == name]
    schema = found["schema"]
    return schema.get("items", schema)["enum"]  # type: ignore[no-any-return]


TAKEN_IN_POST_FIELDS = ["author_id", "in_reply_to_user_id", "referenced_posts"]
"""Fields of the document's ``Post`` that ``PostFieldsParameter`` does not list and X takes in
``post.fields`` (``docs/upstream/OBSERVED.md``, "The author, the reply and the reference are
taken in post.fields")."""


def test_the_post_fields_taken_beside_the_parameter_are_the_documents_too() -> None:
    """Each is a field of the document's ``Post``, the parameter does not list it, and the
    ``tweet.fields`` of the document's stream operations names it, ``referenced_posts`` in the
    guides' spelling."""
    parameters = DOCUMENT["paths"]["/2/tweets/firehose/stream"]["get"]["parameters"]
    (fields,) = [parameter for parameter in parameters if parameter.get("name") == "tweet.fields"]
    stream = fields["schema"]["items"]["enum"]
    for name in TAKEN_IN_POST_FIELDS:
        assert name in SCHEMAS["Post"]["properties"], name
        assert name not in shared("PostFieldsParameter"), name
        assert name.replace("_posts", "_tweets") in stream, name


SENT_AS_REFERENCE_TYPE = ["reposted"]
"""The type of a reference that X sends and the document does not list, beside the document's
three (``docs/upstream/OBSERVED.md``, "A repost is referenced as reposted";
https://github.com/xippios/sdk-x/issues/95)."""


VALUE_SETS: list[tuple[type[StrEnum], list[str]]] = [
    (UserField, shared("UserFieldsParameter")),
    (UserExpansion, shared("UserExpansionsParameter")),
    (PostField, [*shared("PostFieldsParameter"), *TAKEN_IN_POST_FIELDS]),
    (PostExpansion, shared("PostExpansionsParameter")),
    (UsageField, shared("UsageFieldsParameter")),
    (ListField, shared("ListFieldsParameter")),
    (ListExpansion, shared("ListExpansionsParameter")),
    (Granularity, own("/2/tweets/counts/all", "granularity")),
    (Granularity, own("/2/tweets/counts/recent", "granularity")),
    (SortOrder, own("/2/tweets/search/recent", "sort_order")),
    (SortOrder, own("/2/tweets/search/all", "sort_order")),
    (Exclude, own("/2/users/{id}/tweets", "exclude")),
    (
        ReferencedPostType,
        [
            *SCHEMAS["PostReferencedPosts"]["items"]["properties"]["type"]["oneOf"][0]["enum"],
            *SENT_AS_REFERENCE_TYPE,
        ],
    ),
    (PostWithheldScope, SCHEMAS["PostWithheld"]["properties"]["scope"]["enum"]),
    (UserWithheldScope, SCHEMAS["UserWithheld"]["properties"]["scope"]["enum"]),
    (ConnectionStatus, SCHEMAS["UserConnectionStatus"]["items"]["enum"]),
]


@pytest.mark.parametrize(
    ("kind", "values"), VALUE_SETS, ids=[kind.__name__ for kind, _ in VALUE_SETS]
)
def test_a_value_set_is_the_documents(kind: type[StrEnum], values: list[str]) -> None:
    """A value that X adds or drops fails here at the refresh of the snapshot that brings it;
    else a wrapper refuses the one added and sends the one dropped."""
    assert sorted(kind) == sorted(values)


def test_every_value_set_is_compared() -> None:
    """``models.py`` holds no enumeration that the test above leaves out."""
    held = {
        kind
        for kind in vars(models).values()
        if isinstance(kind, type) and issubclass(kind, StrEnum) and kind is not StrEnum
    }
    assert held == {kind for kind, _ in VALUE_SETS}
    assert len(held) == 14


def test_an_id_and_a_username_have_the_documents_patterns() -> None:
    """``ID`` and ``USERNAME`` of ``_query``, the one place of each, are what the document gives
    every id and every username that a wrapper takes."""
    stated: dict[str, set[str]] = {}
    for operations in DOCUMENT["paths"].values():
        operation = operations.get("get", {})
        if re.sub(r"(?=[A-Z])", "_", operation.get("operationId", "")).lower() not in api.__all__:
            continue
        for parameter in operation.get("parameters", []):
            schema = parameter.get("schema", {})
            schema = schema.get("items", schema)
            schema = SCHEMAS.get(schema.get("$ref", "").rpartition("/")[2], schema)
            if "pattern" in schema:
                stated.setdefault(parameter["name"], set()).add(schema["pattern"])
    ids = {name: {f"^{ID.pattern}$"} for name in ("id", "ids", "since_id", "until_id")}
    assert stated == {**ids, "usernames": {f"^{USERNAME.pattern}$"}}


def test_an_enumeration_names_the_document_it_comes_from() -> None:
    """Each docstring, which the adapters publish, names the version of the document and the day
    of its capture, as ``FETCHED.md`` records it (https://github.com/xippios/sdk-x/issues/54)."""
    rows = (UPSTREAM / "FETCHED.md").read_text(encoding="utf-8").splitlines()
    (row,) = [row.split(" | ") for row in rows if row.startswith("| openapi/openapi.json |")]
    url, day = row[1], row[2].partition("T")[0]
    named = f"version {DOCUMENT['info']['version']}, snapshot of {day} ({url})."
    for kind in {kind for kind, _ in VALUE_SETS}:
        assert named in " ".join((kind.__doc__ or "").split()), kind.__name__


def test_an_enumerations_docstring_holds_no_maintainers_note() -> None:
    """The adapters publish each docstring in a tool's schema, so it names the values and their
    document alone, and a maintainers' reason with its citation stands in a comment beside the
    member (sdk-core conventions §8; https://github.com/xippios/sdk-x/issues/103)."""
    for kind in {kind for kind, _ in VALUE_SETS}:
        text = " ".join((kind.__doc__ or "").split())
        assert not re.search(r"conventions|ADR-|github\.com|OBSERVED", text), kind.__name__


def test_a_model_has_every_field_of_its_schema() -> None:
    """``models.py`` promises each field that the document gives an object: the answer to a value
    of ``user.fields`` without one would be billed and then dropped, since a model ignores what
    it does not name."""
    compared = {
        name: model
        for name, model in vars(models).items()
        if isinstance(model, type)
        and issubclass(model, BaseModel)
        and "properties" in SCHEMAS.get(name, {})
    }
    assert len(compared) == 36
    for name, model in compared.items():
        assert set(SCHEMAS[name]["properties"]) - set(model.model_fields) == set(), name
