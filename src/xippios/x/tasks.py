"""Task functions, the public API: the adapters serve ``__all__`` (conventions §2).

Fourteen read tasks, each a thin call of one endpoint wrapper (``api``) that returns one
upstream page as X sends it, the wrapper's response model in ``Result.data``: nothing
is ranked, stored, projected or collected across pages, and the nouns are the OpenAPI
document's, posts, users and Lists (https://github.com/xippios/sdk-x/pull/8). Paging
is the caller's, through the token parameter the operation names (``pagination_token``
or ``next_token``) and the ``next_token`` of the previous page's ``meta``
(``result.data.meta.next_token``). A call sends its one request once: the client repeats
none, since X bills a read (sdk-core ADR-0061, decision 10).

Spend per call, at the prices of ``docs/upstream/pages/pricing.md`` in the snapshot that
``docs/upstream/FETCHED.md`` dates, a post or user read again the same UTC day not billed again
(a soft guarantee, the page says): ``get_users`` and ``get_users_by_ids`` 0.010 USD a user found,
up to 100 (1.00 USD), and 0.005 USD more a user with ``expansions`` (up to 1.50 USD);
``get_user_owned_lists`` 0.005 USD a List returned, up to 100 (0.50 USD), and ``get_list`` 0.005
USD, one List; ``get_user_posts``, ``get_posts``, ``search_recent_posts``, ``search_all_posts`` and
``get_list_posts`` 0.005 USD a post returned, up to 100 (0.50 USD), a List's posts counted as
posts, the upper bound, since the page does not say under which resource they are billed;
``get_list_members`` 0.010 USD a member returned, up to 100 (1.00 USD), counted as users, the
upper bound, likewise; ``count_posts`` 0.010 USD and ``count_recent_posts`` 0.005 USD a request,
every request, since counts are not deduplicated; ``get_usage`` and ``get_usage_credits`` no
price, the page states none.

The fields each task asks for are fixed, the sets that the fixtures were recorded with
(``USER_FIELDS``, ``MEMBER_FIELDS``, ``POST_FIELDS`` and ``LIST_FIELDS``), and no task takes
``expansions`` but ``get_users`` and ``get_users_by_ids``, whose one value is
``most_recent_post_id`` (https://github.com/xippios/sdk-x/pull/8,
https://github.com/xippios/sdk-x/issues/62). What identifies the answer is positional, and
every other argument is keyword-only, the paging token before the times (sdk-core ADR-0061,
decision 5) and the ids, the posts left out and the order after them, under X's names
(https://github.com/xippios/sdk-x/issues/25). A default is X's own where the document states
one, but for the page of a List's posts and of its members and of a user's Lists, 10 where X's
is 100: X bills each post, member and List, so a call that names no size would cost ten times as
much. A user's posts,
for which the document states no default, take the same 10 (ADR-0001, decision 4, amendment of
2026-12-02; sdk-core ADR-0060, decision 8, amendment 2026-12-02). The largest page is X's own
too, but for the archive search, ``ARCHIVE_SEARCH_PAGE_LIMIT``.

Release metadata, the same for every task: ``meta.source`` is the source slug ``"x"``,
``meta.endpoint`` the operation's id (``getUsersPosts``), ``meta.retrieved_at`` the time
the answer arrived, the wrapper's ``Answer.retrieved_at``, ``meta.request`` the parameters sent,
under the names X takes (``user.fields``, ``max_results``), a paging token as sent, since
``_client.py`` declares X's cursors data, and ``meta.total`` ``None``: X reports no count
of the records matching a request, only ``result_count``, the items of this page
(sdk-core ADR-0034). ``meta.published_at`` is ``None`` for every task: X states no
release time for a page, each post carries its own ``created_at``, and a newest time the
package computes across records is no release time (sdk-core ADR-0041, decision 1;
conventions §4; https://github.com/xippios/sdk-x/pull/8). ``meta.vintage`` is
``None``, X having no release identifier.

A 200 that carries ``errors`` is returned as the page. ``get_users``, ``get_users_by_ids`` and
``get_posts`` ask for a list, so the page has one form however many of the usernames or ids X
finds: what it finds in ``data`` and a problem in ``errors`` for each that it does not.
``get_user_posts``, ``get_user_owned_lists``, ``get_list``, ``get_list_posts`` and
``get_list_members`` name one user or one List in their path, so a page without ``data`` whose every
problem is ``resource-not-found`` is X's answer that it has none, and raises ``NotFoundError`` with
X's words (conventions §5; ADR-0002, decision 2; https://github.com/xippios/sdk-x/issues/63;
https://github.com/xippios/sdk-x/issues/89; https://github.com/xippios/sdk-x/issues/40).
``get_user_posts`` and ``get_list_posts`` raise
``AuthError`` with X's words for such a page whose every problem is
``not-authorized-for-resource``, X's documented answer for a protected user's posts or a private
List's, where 0.3.0 returned the page (conventions §5; ADR-0002, decision 3;
https://github.com/xippios/sdk-x/issues/32). The other tasks return such a page as sent: for a List
that X withholds, ``get_list`` and ``get_list_members`` give no ``data`` and X's problem in
``errors`` (ADR-0002, decision 4 with its amendments; https://github.com/xippios/sdk-x/issues/124).
The task decides, never ``classify``, which maps the error answers alone (ADR-0002, decision 1).
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Literal

from xippios.core import Answer, AuthError, NotFoundError, Result, ResultCap, ResultMeta, sync

from xippios.x import api
from xippios.x._client import SOURCE
from xippios.x.api._query import bounded, chosen, instant, text
from xippios.x.models import (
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
    ListField,
    PostField,
    Problem,
    SearchPostsAllResponse,
    SearchPostsRecentResponse,
    SortOrder,
    UsageField,
    UserExpansion,
    UserField,
)

# In the order an agent meets them, which the adapters keep for the tools and routes: users
# first, whose ids the posts tasks take, then the posts, the counts and the Lists, a user's Lists
# first, whose ids the other List tasks take, each new task after the one it stands beside, the
# usage last (https://github.com/xippios/sdk-x/pull/8).
__all__ = [  # noqa: RUF022
    "get_users",
    "get_users_by_ids",
    "get_user_posts",
    "get_posts",
    "search_recent_posts",
    "search_all_posts",
    "count_posts",
    "count_recent_posts",
    "get_user_owned_lists",
    "get_list",
    "get_list_posts",
    "get_list_members",
    "get_usage",
    "get_usage_credits",
]

# A task named here is Python-only: no tool, no route; the adapters skip it (sdk-core ADR-0040
# decision 4).
BULK_TASKS: frozenset[str] = frozenset()

MCP_INSTRUCTIONS = (
    "X API v2 via xippios. Tools are read-only. Each call sends one request to X, and an "
    "answer with data spends the key's prepaid X credits: a tool's description gives its "
    "price, so ask for no more than the question needs, and x_get_usage_credits gives the "
    "credits left. x_get_users turns usernames into the user ids that x_get_user_posts takes, "
    "x_get_users_by_ids reads the users behind the ids that posts and members carry, and "
    "x_get_posts reads posts by the ids that other tools return. x_search_recent_posts searches "
    "the last seven days and x_search_all_posts the full archive. x_get_user_owned_lists gives "
    "the List ids that x_get_list, x_get_list_posts and x_get_list_members take. Posts, members, "
    "Lists and counts come one page a call: where data.meta holds a next_token, the same call "
    "with that token, as pagination_token in x_get_user_posts, x_get_user_owned_lists, "
    "x_get_list_posts and x_get_list_members and as next_token in x_search_recent_posts, "
    "x_search_all_posts, x_count_posts and x_count_recent_posts, returns the next page and "
    "spends again."
)
"""The server's instructions, which an agent reads before it picks a tool: the spend and the
credits left, the order of the tools and the paging (https://github.com/xippios/sdk-x/issues/29,
https://github.com/xippios/sdk-x/issues/26)."""

MCP_CAPS: Mapping[str, ResultCap] = {
    "get_users": ResultCap(
        max_bytes=160_000,
        note="ask for fewer usernames in a call, about 65 with expansions, to see the rest",
    ),
    "get_users_by_ids": ResultCap(
        max_bytes=160_000,
        note="ask for fewer ids in a call, about 65 with expansions, to see the rest",
    ),
    "get_user_posts": ResultCap(
        max_bytes=140_000,
        note=(
            "ask for fewer posts with max_results, or narrow start_time and end_time, and page "
            "on with pagination_token to see the rest"
        ),
    ),
    "get_posts": ResultCap(
        max_bytes=140_000,
        note="ask for fewer ids in a call to see the rest",
    ),
    "search_recent_posts": ResultCap(
        max_bytes=140_000,
        note=(
            "ask for fewer posts with max_results, or narrow start_time and end_time, and page "
            "on with next_token to see the rest"
        ),
    ),
    "search_all_posts": ResultCap(
        max_bytes=140_000,
        note=(
            "ask for fewer posts with max_results, or narrow start_time and end_time, and page "
            "on with next_token to see the rest"
        ),
    ),
    "count_posts": ResultCap(
        note=(
            "minute buckets over more than about 14 hours pass the cap: count by hour (the "
            "default) or day, whose 31 days fit, or bring start_time and end_time within "
            "about 14 hours, to see the rest"
        ),
    ),
    "count_recent_posts": ResultCap(
        note=(
            "minute buckets over more than about 14 hours pass the cap: count by hour (the "
            "default) or day, whose seven days fit, or bring start_time and end_time within "
            "about 14 hours, to see the rest"
        ),
    ),
    "get_user_owned_lists": ResultCap(
        note=(
            "ask for fewer Lists with max_results and page on with pagination_token to see the rest"
        ),
    ),
    "get_list_posts": ResultCap(
        max_bytes=140_000,
        note=(
            "ask for fewer posts with max_results and page on with pagination_token to see the rest"
        ),
    ),
    "get_list_members": ResultCap(
        max_bytes=160_000,
        note=(
            "ask for fewer members with max_results and page on with pagination_token to see the "
            "rest"
        ),
    ),
}
"""Per-tool caps that hold a whole page (conventions §8; sdk-core ADR-0038 decisions 2 and 4;
ADR-0003; https://github.com/xippios/sdk-x/pull/8).

A task's result is one page, a model whose list, its posts, users or buckets, is its rows,
and within its byte bound it returns whole, however many rows it holds; ``max_rows`` stays
the family's 200. Past the byte bound its rows are cut, to the row and the byte bound,
with the note, and its other fields stay whole, ``includes`` among them, and so does its
``next_token``, which leads past the rows the cut left out: asking again for fewer, as the
note says, shows them. Two pages are not cut so and come back as the note and a preview of
their text, which loses the ``next_token``: a page that carries ``errors`` beside
``data``, which holds two lists, a lookup with a username X does not find among them, and
a lookup whose ``includes`` alone pass the bound. No tool pages its cut answer, since a
second run of its task would send X a second request (sdk-core ADR-0061, decision 9).

Measured on the recorded fixtures as core serialises them (compact JSON, ``None`` fields
included): a post is about 960 bytes besides its ``text``, and 125 more with its
``author_id``, the ``in_reply_to_user_id`` of a reply and two ``referenced_posts``, ids of 19
digits; its ``text`` held up to 302 characters where X sent no ``note_post``
(``docs/upstream/OBSERVED.md``, "The text of a long post is cut"). A user is about 840 bytes
besides its free texts (a ``description`` of at most 160 characters, a ``name`` of 50, a
``location`` of 30), a List's member, a user without ``url``, about 790, a count's bucket 77
bytes, the envelope about 600. So 100 posts with 302-character ASCII texts take
100 x (960 + 125 + 302) + 600 = 139,300 bytes, under 140,000 for the post tools,
``get_posts``' 100 ids among them; a long post's ``note_post``, its whole text, can pass the
bound with a few posts, and the page is cut with the note
(https://github.com/xippios/sdk-x/issues/24). 100 users with the longest free texts take
100 x (840 + 240) + 600 = 108,600, under 160,000 for ``get_users``, which leaves room for
non-ASCII text, and with ``expansions`` each user brings a post besides, 100 x (1,080 + 1,387)
+ 600 = 247,300, so about 65 users with their posts fit, and so for ``get_users_by_ids``; 100
members take 100 x (790 + 240) + 600 = 103,600, under the same 160,000 for ``get_list_members``.
A List is about 190 bytes besides its ``name`` of at most 25 characters and its ``description``
of at most 100, the bounds of the OpenAPI document's ``CreateListsRequest``, so 100 Lists take
100 x (190 + 125) + 600 = 32,100 bytes, and 57,100 in a script of three bytes a character, under
the family's 64 KB that ``get_user_owned_lists`` keeps, with a note that names its parameters.
``count_posts`` keeps the
family's 64 KB: a page of 31 days of hours, 744 buckets, takes 744 x 78 + 400 = 58,432 bytes,
and only minutes over more than about 14 hours (about 840 buckets) pass it; so does
``count_recent_posts``, whose seven days of hours, about 168 buckets, take about 13,500.
``get_list``, one List, ``get_usage``, at most 90 days, and ``get_usage_credits``, one balance,
stay under the default and have no entry. Each note names the tool's own parameters.
"""

USER_FIELDS = (
    UserField.CREATED_AT,
    UserField.DESCRIPTION,
    UserField.LOCATION,
    UserField.PROTECTED,
    UserField.PUBLIC_METRICS,
    UserField.VERIFIED_TYPE,
    UserField.URL,
)
"""The ``user.fields`` ``get_users`` asks for beyond ``id``, ``name`` and ``username``
(https://github.com/xippios/sdk-x/pull/8)."""

MEMBER_FIELDS = tuple(field for field in USER_FIELDS if field is not UserField.URL)
"""The ``user.fields`` ``get_list_members`` asks for: ``USER_FIELDS`` without ``url``. A List's
members are other accounts, whose ``url`` the recorder refuses, since its rewrite does not cover
it (``NOT_ADMITTED_FOR`` in ``scripts/record_fixture.py``), so the recorded page replays as sent
(https://github.com/xippios/sdk-x/issues/23)."""

USER_EXPANSIONS = (UserExpansion.MOST_RECENT_POST_ID,)
"""The ``expansions`` ``get_users`` takes. X's two other values, ``affiliation`` and
``pinned_post_id``, bring billed objects that no recording holds, and stay out of reach until
one does (https://github.com/xippios/sdk-x/issues/62)."""

POST_FIELDS = (
    PostField.CREATED_AT,
    PostField.LANG,
    PostField.PUBLIC_METRICS,
    PostField.CONVERSATION_ID,
    PostField.AUTHOR_ID,
    PostField.IN_REPLY_TO_USER_ID,
    PostField.REFERENCED_POSTS,
    PostField.NOTE_POST,
)
"""The ``post.fields`` every task that returns posts asks for beyond ``id`` and ``text``,
with which X answers in the document's names (https://github.com/xippios/sdk-x/pull/8).

The last four give a post its author, the user that it answers, the posts that it reposts,
quotes or answers, by id, and the whole text of a long post, whose ``text`` X cuts
(https://github.com/xippios/sdk-x/issues/24). X takes the first three in ``post.fields``,
though the document lists them as expansions alone (``docs/upstream/OBSERVED.md``, "The
author, the reply and the reference are taken in post.fields" and "The text of a long post is
cut"); as fields they bring ids and none of the objects that X bills."""

USAGE_FIELDS = tuple(UsageField)
"""Every ``usage.fields`` value: ``get_usage`` returns the whole ``Usage``."""

LIST_FIELDS = tuple(ListField)
"""Every ``list.fields`` value: ``get_user_owned_lists`` and ``get_list`` return a List whole, since
X bills a List whatever fields it brings (https://github.com/xippios/sdk-x/issues/27)."""

SEARCH_QUERY_LIMIT = 512
"""Characters of a recent search's query: "512 query length" for ``GET
/2/tweets/search/recent`` (``pages/rate-limits.md``), where the OpenAPI document allows
4,096, Enterprise's."""

ARCHIVE_SEARCH_QUERY_LIMIT = 1024
"""Characters of an archive search's query: "1,024 characters" for a self-serve app
(``pages/search-operators.md``, "Query limitations") and "1024 query length" for ``GET
/2/tweets/search/all`` (``pages/rate-limits.md``), where the OpenAPI document allows 4,096,
Enterprise's."""

ARCHIVE_SEARCH_PAGE_LIMIT = 100
"""Posts on a page of the archive search, where X takes up to 500: one call returns 100 posts at
most, and the cap of the post tools holds such a page whole (ADR-0001, decision 4; ADR-0003,
amendment of 2026-12-27; https://github.com/xippios/sdk-x/issues/117)."""

COUNTS_QUERY_LIMIT = 1024
"""Characters of a full-archive count's query: "1,024-character query length (4,096 for
Enterprise)" (``pages/post-counts.md``)."""

RECENT_COUNTS_QUERY_LIMIT = 512
"""Characters of a recent count's query: "512-character query length" (``pages/post-counts.md``,
"Recent counts") and "512 query length" for ``GET /2/tweets/counts/recent``
(``pages/rate-limits.md``), where the OpenAPI document allows 4,096, Enterprise's."""

_NOT_FOUND = "resource-not-found"
_WITHHELD = "not-authorized-for-resource"


def _values(fields: Sequence[Any]) -> list[str]:
    return [str(field) for field in fields]


def _result[T](answer: Answer[T], endpoint: str, request: dict[str, Any]) -> Result[T]:
    """The page with the meta every task gives.

    It holds the time the page arrived, and no ``published_at``, no ``vintage`` and no
    ``total``.
    """
    meta = ResultMeta(
        source=SOURCE, endpoint=endpoint, retrieved_at=answer.retrieved_at, request=request
    )
    return Result(data=answer.payload, meta=meta)


def _when(name: str, value: datetime | None) -> str | None:
    return None if value is None else instant(name, value)


_NAMED_IN_THE_PATH = (
    GetUsersPostsResponse
    | GetUsersOwnedListsResponse
    | GetListsByIdResponse
    | GetListsPostsResponse
    | GetListsMembersResponse
)


def _absent(where: str, page: _NAMED_IN_THE_PATH) -> None:
    """Raise ``NotFoundError`` for a page without ``data`` whose problems are all not-found.

    X answers an unknown id so, with HTTP 200 (``docs/upstream/OBSERVED.md``, "An unknown id in
    the path is a 200 without data"), and the task that names one user or List decides on it
    (ADR-0002, decision 2). ``where`` is the request's method and path, e.g. ``GET
    /2/users/61853389/tweets``, as conventions §5 asks of an error's text; never its query.
    """
    if page.data or not page.errors:
        return
    if all(_kind(problem) == _NOT_FOUND for problem in page.errors):
        said = "; ".join(problem.detail for problem in page.errors)
        raise NotFoundError(f"X found nothing (HTTP 200 from {where}): {said}", source=SOURCE)


def _withheld(where: str, page: GetUsersPostsResponse | GetListsPostsResponse) -> None:
    """Raise ``AuthError`` for a page without ``data`` whose problems all withhold content.

    ``not-authorized-for-resource`` is X's documented problem for "private/protected content"
    (``docs/upstream/pages/response-codes-and-errors.md``), a protected user's posts or a private
    List's: the page is empty while the posts exist, so the error says that X keeps them from the
    key, where 0.3.0 returned the page (https://github.com/xippios/sdk-x/issues/32). No recording
    holds it, so it is read in the form of X's answer for an unknown id, a 200 without ``data``
    (``docs/upstream/OBSERVED.md``, "An unknown id in the path is a 200 without data"); where X
    answers with a 403 instead, ``classify`` leaves it to core, which raises ``AuthError`` too.
    The error's ``status`` is the 200 that X sent (ADR-0002, decision 3). ``where`` is the
    request's method and path, as for ``_absent``.
    """
    if page.data or not page.errors:
        return
    if all(_kind(problem) == _WITHHELD for problem in page.errors):
        said = "; ".join(problem.detail for problem in page.errors)
        raise AuthError(
            f"X refused access (HTTP 200 from {where}): {said}", status=200, source=SOURCE
        )


def _kind(problem: Problem) -> str:
    """The last segment of a problem's type, ``resource-not-found`` say."""
    return problem.type.rstrip("/").rsplit("/", 1)[-1]


def _query(query: str, limit: int) -> str:
    """``query`` when it is 1 to ``limit`` characters, else ``InvalidRequestError``."""
    return text("query", query, max_length=limit)


def _expansions(values: Sequence[str]) -> list[UserExpansion]:
    """``values`` when each is one of ``USER_EXPANSIONS``, else ``InvalidRequestError``."""
    chosen("expansions", values, USER_EXPANSIONS)
    return [UserExpansion(value) for value in values]


async def get_users_async(
    usernames: list[str], *, expansions: list[Literal["most_recent_post_id"]] | None = None
) -> Result[GetUsersByUsernamesResponse]:
    """Get X users by username: profile, creation date, public metrics and verified type.

    One request (``GET /2/users/by``) for up to 100 usernames. The users found are in
    ``data``, each with ``id`` (which ``get_user_posts``, over MCP the tool
    ``x_get_user_posts``, takes), ``name``, ``username``, ``created_at``, ``description``,
    ``location``, ``protected``, ``public_metrics`` (followers, following, posts, lists,
    likes, media), ``verified_type`` and ``url``.
    Each username X does not find is a problem in ``errors``, named by its
    ``resource_id``; when X finds none, the page holds the problems and no ``data``.
    Price: 0.010 USD a user found, and 0.005 USD more a user with ``expansions``: at most
    1.00 USD a call for 100 users, up to 1.50 USD for 100 users with their posts.

    Args:
        usernames: 1 to 100 handles without ``@``, each up to 15 letters, digits or
            underscores, e.g. ``["USDA", "FAO", "XDevelopers"]``.
        expansions: ``["most_recent_post_id"]`` puts each user's most recent post, with
            the fields that the post tasks ask for, its ``author_id`` among them, into
            ``includes.posts``; ``None``, the default, leaves it out. No other value is
            taken.
    """
    expanded = None if expansions is None else _expansions(expansions)
    post_fields = None if expanded is None else POST_FIELDS
    answer = await api.get_users_by_usernames(
        usernames, user_fields=USER_FIELDS, expansions=expanded, post_fields=post_fields
    )
    request = {
        "usernames": list(usernames),
        "user.fields": _values(USER_FIELDS),
        "expansions": None if expanded is None else _values(expanded),
        "post.fields": None if post_fields is None else _values(post_fields),
    }
    return _result(answer, "getUsersByUsernames", request)


get_users = sync(get_users_async)


async def get_users_by_ids_async(
    ids: list[str], *, expansions: list[Literal["most_recent_post_id"]] | None = None
) -> Result[GetUsersByIdsResponse]:
    """Get X users by id: profile, creation date, public metrics and verified type.

    One request (``GET /2/users``) for up to 100 user ids, those that posts carry as
    ``author_id`` and ``in_reply_to_user_id`` and a List's members as ``id``. The users found
    are in ``data``, each with ``id``, ``name``, ``username``, ``created_at``, ``description``,
    ``location``, ``protected``, ``public_metrics`` (followers, following, posts, lists, likes,
    media), ``verified_type`` and ``url``, as ``get_users`` (over MCP, ``x_get_users``) gives
    them by username. Each id X does not find is a problem in ``errors``, named by its
    ``resource_id``; when X finds none, the page holds the problems and no ``data``.
    Price: 0.010 USD a user found, and 0.005 USD more a user with ``expansions``: at most 1.00
    USD a call for 100 users, up to 1.50 USD for 100 users with their posts.

    Args:
        ids: 1 to 100 user ids, each up to 19 digits, e.g. ``["61853389", "19649135"]``
            (@USDA, @FAO).
        expansions: ``["most_recent_post_id"]`` puts each user's most recent post, with
            the fields that the post tasks ask for, its ``author_id`` among them, into
            ``includes.posts``; ``None``, the default, leaves it out. No other value is
            taken.
    """
    expanded = None if expansions is None else _expansions(expansions)
    post_fields = None if expanded is None else POST_FIELDS
    answer = await api.get_users_by_ids(
        ids, user_fields=USER_FIELDS, expansions=expanded, post_fields=post_fields
    )
    request = {
        "ids": list(ids),
        "user.fields": _values(USER_FIELDS),
        "expansions": None if expanded is None else _values(expanded),
        "post.fields": None if post_fields is None else _values(post_fields),
    }
    return _result(answer, "getUsersByIds", request)


get_users_by_ids = sync(get_users_by_ids_async)


async def get_user_posts_async(
    id: str,
    *,
    max_results: int = 10,
    pagination_token: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    since_id: str | None = None,
    until_id: str | None = None,
    exclude: list[Exclude] | None = None,
) -> Result[GetUsersPostsResponse]:
    """Get one page of an X user's posts, newest first, with or without reposts and replies.

    One request (``GET /2/users/{id}/tweets``). The posts are in ``data``, each with
    ``id``, ``text``, ``created_at``, ``lang``, ``public_metrics`` (reposts, replies,
    likes, quotes, bookmarks, views), ``conversation_id``, ``author_id`` and
    ``edit_history_post_ids``, a reply its ``in_reply_to_user_id``, a repost, quote or reply
    its ``referenced_posts`` (id and type, a repost's ``reposted`` as X sends it), and a long
    post its whole text in ``note_post``; ``data.meta`` holds ``result_count``,
    ``newest_id``, ``oldest_id`` and the ``next_token`` of the next page, absent on the
    last. X may return fewer posts than ``max_results`` while more exist. ``since_id`` reads
    only the posts after one read before.
    A user id X does not find raises ``NotFoundError``, and a user whose posts X withholds, a
    protected one say, ``AuthError`` with X's words. Price: 0.005 USD a post returned, at most
    0.50 USD a call.

    Args:
        id: The user's id, up to 19 digits, from the ``data[].id`` of ``get_users`` (over
            MCP, the tool ``x_get_users``), e.g. ``"61853389"`` (@USDA).
        max_results: Posts on the page, from 5 to 100, e.g. ``50``. The default is
            ``10``, where X documents none, since X bills each post returned: a call
            without it costs at most 0.05 USD and not the 0.50 USD of a page of 100.
        pagination_token: The page to return: pass the ``next_token`` from the previous
            page's ``meta`` (``data.meta.next_token``); ``None``, the default, returns the
            newest page. ``meta.request`` keeps it as sent.
        start_time: The oldest creation time, a datetime with a zone on or after
            2010-11-06, e.g. ``"2026-10-01T00:00:00Z"``; ``None`` sets no bound.
        end_time: The newest creation time, likewise, e.g. ``"2026-10-29T00:00:00Z"``.
        since_id: Only posts newer than this post id, up to 19 digits, e.g. the
            ``data.meta.newest_id`` of a page read before, so that the call returns the new
            posts alone; ``None`` sets no bound. Below ``until_id`` where both are given,
            else refused before the call.
        until_id: Only posts older than this post id, likewise, e.g. a page's
            ``data.meta.oldest_id``.
        exclude: The posts left out, ``["replies"]``, ``["retweets"]`` (reposts) or both,
            e.g. ``["replies", "retweets"]`` for the user's original posts alone, which
            spends nothing on the others; ``None``, the default, leaves none out.
    """
    answer = await api.get_users_posts(
        id,
        max_results=max_results,
        pagination_token=pagination_token,
        start_time=start_time,
        end_time=end_time,
        since_id=since_id,
        until_id=until_id,
        exclude=exclude,
        post_fields=POST_FIELDS,
    )
    _absent(f"GET /2/users/{id}/tweets", answer.payload)
    _withheld(f"GET /2/users/{id}/tweets", answer.payload)
    request = {
        "id": id,
        "max_results": max_results,
        "pagination_token": pagination_token,
        "start_time": _when("start_time", start_time),
        "end_time": _when("end_time", end_time),
        "since_id": since_id,
        "until_id": until_id,
        "exclude": None if exclude is None else _values(exclude),
        "post.fields": _values(POST_FIELDS),
    }
    return _result(answer, "getUsersPosts", request)


get_user_posts = sync(get_user_posts_async)


async def get_posts_async(ids: list[str]) -> Result[GetPostsByIdsResponse]:
    """Get X posts by id: text, creation time, language, public metrics and conversation.

    One request (``GET /2/tweets``) for up to 100 post ids. The posts found are in ``data``,
    each with ``id``, ``text``, ``created_at``, ``lang``, ``public_metrics`` (reposts,
    replies, likes, quotes, bookmarks, views), ``conversation_id``, ``author_id`` and
    ``edit_history_post_ids``, a reply its ``in_reply_to_user_id``, a repost, quote or reply
    its ``referenced_posts`` (id and type, a repost's ``reposted`` as X sends it), and a long
    post its whole text in ``note_post``; ``data.meta`` holds ``result_count``. Each id X does
    not find is a problem in ``errors``, beside the posts found. A post's id comes from another
    task's posts: the post that started a conversation older than seven days, by its
    ``conversation_id``, or an earlier version of an edited post. Price: 0.005 USD a post
    returned, at most 0.50 USD a call.

    Args:
        ids: 1 to 100 post ids, each up to 19 digits, from the ``id``, ``conversation_id``
            or ``edit_history_post_ids`` of a post that another task returned, e.g.
            ``["2115806101480337475"]`` (a post of @USDA).
    """
    answer = await api.get_posts_by_ids(ids, post_fields=POST_FIELDS)
    request = {"ids": list(ids), "post.fields": _values(POST_FIELDS)}
    return _result(answer, "getPostsByIds", request)


get_posts = sync(get_posts_async)


async def search_recent_posts_async(
    query: str,
    *,
    max_results: int = 10,
    next_token: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    since_id: str | None = None,
    until_id: str | None = None,
    sort_order: SortOrder | None = None,
) -> Result[SearchPostsRecentResponse]:
    """Search the X posts of the last seven days with a query, one page, newest first.

    One request (``GET /2/tweets/search/recent``). The posts are in ``data``, each with
    ``id``, ``text``, ``created_at``, ``lang``, ``public_metrics``, ``conversation_id``,
    ``author_id`` and ``edit_history_post_ids``, a reply its ``in_reply_to_user_id``, a
    repost, quote or reply its ``referenced_posts`` (id and type, a repost's ``reposted`` as X
    sends it), and a long post its whole text in ``note_post``; an edited post's earlier
    versions come as posts of their own.
    ``data.meta`` holds ``result_count``, ``newest_id``, ``oldest_id`` and the
    ``next_token`` of the next page, absent on the last; no match is an empty page. A
    query X cannot parse raises ``InvalidRequestError`` with X's words. For older posts X
    documents its full-archive search, ``search_all_posts`` (over MCP, the tool
    ``x_search_all_posts``), at the same price.
    Price: 0.005 USD a post returned, at most 0.50 USD a call.

    Args:
        query: X's search syntax
            (https://docs.x.com/x-api/posts/search/integrate/operators.md), at most 512
            characters (https://docs.x.com/x-api/fundamentals/rate-limits.md), e.g.
            ``"from:USDA"``, ``"from:USDA -is:retweet -is:reply"`` or
            ``"wheat from:USDA"``, or ``"conversation_id:2115806101480337475"`` for a
            conversation, the post that started it and the replies, by the
            ``conversation_id`` of any post of it; longer is refused before the call.
        max_results: Posts on the page, from 10 to 100, e.g. ``10`` (the default) or
            ``50``.
        next_token: The page to return: pass the ``next_token`` from the previous page's
            ``meta`` (``data.meta.next_token``); ``None``, the default, returns the newest
            page. ``meta.request`` keeps it as sent.
        start_time: The oldest creation time, a datetime with a zone within the last
            seven days, e.g. ``"2026-10-27T00:00:00Z"``; ``None`` sets no bound.
        end_time: The newest creation time, likewise, e.g. ``"2026-10-29T12:00:00Z"``.
        since_id: Only posts newer than this post id, up to 19 digits, e.g. the
            ``data.meta.newest_id`` of a page read before, so that the call returns the new
            posts alone; give it or ``start_time``, not both, else it is refused before the
            call.
        until_id: Only posts older than this post id, likewise, e.g. a page's
            ``data.meta.oldest_id``; give it or ``end_time``, not both.
        sort_order: The order of the posts, ``"recency"`` or ``"relevancy"``; ``None``, the
            default, sends none, and X returns the newest first.
    """
    sent = _query(query, SEARCH_QUERY_LIMIT)
    answer = await api.search_posts_recent(
        sent,
        max_results=max_results,
        next_token=next_token,
        start_time=start_time,
        end_time=end_time,
        since_id=since_id,
        until_id=until_id,
        sort_order=sort_order,
        post_fields=POST_FIELDS,
    )
    request = {
        "query": sent,
        "max_results": max_results,
        "next_token": next_token,
        "start_time": _when("start_time", start_time),
        "end_time": _when("end_time", end_time),
        "since_id": since_id,
        "until_id": until_id,
        "sort_order": None if sort_order is None else SortOrder(sort_order).value,
        "post.fields": _values(POST_FIELDS),
    }
    return _result(answer, "searchPostsRecent", request)


search_recent_posts = sync(search_recent_posts_async)


async def search_all_posts_async(
    query: str,
    *,
    max_results: int = 10,
    next_token: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    since_id: str | None = None,
    until_id: str | None = None,
    sort_order: SortOrder | None = None,
) -> Result[SearchPostsAllResponse]:
    """Search the X posts of the full archive with a query, one page, newest first.

    One request (``GET /2/tweets/search/all``), X's full-archive search, where
    ``search_recent_posts`` (over MCP, the tool ``x_search_recent_posts``) covers the last seven
    days. The posts are in ``data``, each with ``id``, ``text``, ``created_at``, ``lang``,
    ``public_metrics``, ``conversation_id``, ``author_id`` and ``edit_history_post_ids``, a reply
    its ``in_reply_to_user_id``, a repost, quote or reply its ``referenced_posts`` (id and type, a
    repost's ``reposted`` as X sends it), and a long post its whole text in ``note_post``.
    ``data.meta`` holds ``result_count``, ``newest_id``, ``oldest_id`` and the ``next_token``
    of the next page, absent on the last; no match is an empty page. A query X cannot parse
    raises ``InvalidRequestError`` with X's words. Price: 0.005 USD a post returned, at most
    0.50 USD a call.

    Args:
        query: X's search syntax
            (https://docs.x.com/x-api/posts/search/integrate/operators.md), at most 1,024
            characters (https://docs.x.com/x-api/fundamentals/rate-limits.md), e.g.
            ``"from:USDA"``, ``"from:USDA -is:retweet -is:reply"`` or
            ``"wheat from:USDA"``, or ``"conversation_id:2115806101480337475"`` with a
            ``start_time`` before its first post for a conversation older than seven days; a
            longer query is refused before the call.
        max_results: Posts on the page, from 10 to 100, e.g. ``10`` (the default) or
            ``50``; more are refused before the call, though X takes up to 500, so that one
            call spends no more than another post task's.
        next_token: The page to return: pass the ``next_token`` from the previous page's
            ``meta`` (``data.meta.next_token``); ``None``, the default, returns the newest
            page. ``meta.request`` keeps it as sent.
        start_time: The oldest creation time, a datetime with a zone, e.g.
            ``"2026-10-01T00:00:00Z"``; ``None`` leaves the range to X, whose document does
            not state it, so name it for posts older than seven days.
        end_time: The newest creation time, likewise, e.g. ``"2026-10-29T00:00:00Z"``.
        since_id: Only posts newer than this post id, up to 19 digits, e.g. the
            ``data.meta.newest_id`` of a page read before; give it or ``start_time``, not
            both, else it is refused before the call.
        until_id: Only posts older than this post id, likewise, e.g. a page's
            ``data.meta.oldest_id``; give it or ``end_time``, not both.
        sort_order: The order of the posts, ``"recency"`` or ``"relevancy"``; ``None``, the
            default, sends none, and X returns the newest first.
    """
    sent = _query(query, ARCHIVE_SEARCH_QUERY_LIMIT)
    bounded("max_results", max_results, low=10, high=ARCHIVE_SEARCH_PAGE_LIMIT)
    answer = await api.search_posts_all(
        sent,
        max_results=max_results,
        next_token=next_token,
        start_time=start_time,
        end_time=end_time,
        since_id=since_id,
        until_id=until_id,
        sort_order=sort_order,
        post_fields=POST_FIELDS,
    )
    request = {
        "query": sent,
        "max_results": max_results,
        "next_token": next_token,
        "start_time": _when("start_time", start_time),
        "end_time": _when("end_time", end_time),
        "since_id": since_id,
        "until_id": until_id,
        "sort_order": None if sort_order is None else SortOrder(sort_order).value,
        "post.fields": _values(POST_FIELDS),
    }
    return _result(answer, "searchPostsAll", request)


search_all_posts = sync(search_all_posts_async)


async def count_posts_async(
    query: str,
    *,
    granularity: Granularity = Granularity.HOUR,
    next_token: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    since_id: str | None = None,
    until_id: str | None = None,
) -> Result[GetPostsCountsAllResponse]:
    """Count the X posts matching a query over the full archive, by day, hour or minute.

    One request (``GET /2/tweets/counts/all``) for one page of up to 31 days, the newest
    first page by page (without ``start_time`` X chooses the range); within the page the
    buckets in ``data`` run oldest first, each with ``start``, ``end`` and
    ``post_count``. ``data.meta`` holds ``total_post_count``, the page's sum, and the
    ``next_token`` of the days before. A page of hours holds up to 744 buckets, of
    minutes 44,640: ``hour``, upstream's default, or ``day`` is the usual choice, and
    minutes over more than about 14 hours pass the MCP tool's result cap. Price: 0.010 USD
    a request, every request, since counts are not deduplicated.

    Args:
        query: X's search syntax
            (https://docs.x.com/x-api/posts/search/integrate/operators.md), at most 1,024
            characters (https://docs.x.com/x-api/posts/counts/introduction.md), e.g.
            ``"from:USDA"`` or ``"from:USDA -is:retweet -is:reply"`` (original posts
            only); longer is refused before the call.
        granularity: The bucket, ``"hour"`` (upstream's default, and this task's),
            ``"day"`` or ``"minute"``.
        next_token: The page to return: pass the ``next_token`` from the previous page's
            ``meta`` (``data.meta.next_token``); ``None``, the default, returns the first
            page. ``meta.request`` keeps it as sent.
        start_time: The oldest time counted, a datetime with a zone, e.g.
            ``"2026-07-31T00:00:00Z"``; ``None`` leaves the range to upstream.
        end_time: The newest time counted, likewise, e.g. ``"2026-10-29T00:00:00Z"``.
        since_id: The post that the count starts from, by its id of up to 19 digits, e.g.
            the ``id`` of a post from ``search_recent_posts`` (over MCP,
            ``x_search_recent_posts``); ``None`` sets no bound. Without ``start_time``, X
            starts at that post's time and counts the post itself, as recorded, and no
            answer beside ``start_time`` is recorded.
        until_id: The post that the count ends at, by its id of up to 19 digits;
            ``None`` sets no bound.
    """
    sent = _query(query, COUNTS_QUERY_LIMIT)
    answer = await api.get_posts_counts_all(
        sent,
        granularity=granularity,
        next_token=next_token,
        start_time=start_time,
        end_time=end_time,
        since_id=since_id,
        until_id=until_id,
    )
    request = {
        "query": sent,
        "granularity": Granularity(granularity).value,
        "next_token": next_token,
        "start_time": _when("start_time", start_time),
        "end_time": _when("end_time", end_time),
        "since_id": since_id,
        "until_id": until_id,
    }
    return _result(answer, "getPostsCountsAll", request)


count_posts = sync(count_posts_async)


async def count_recent_posts_async(
    query: str,
    *,
    granularity: Granularity = Granularity.HOUR,
    next_token: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    since_id: str | None = None,
    until_id: str | None = None,
) -> Result[GetPostsCountsRecentResponse]:
    """Count the X posts of the last seven days matching a query, by day, hour or minute.

    One request (``GET /2/tweets/counts/recent``) for one page of the last seven days, or of
    the range between ``start_time`` and ``end_time`` within them; the buckets in ``data``
    run oldest first, each with ``start``, ``end`` and ``post_count``. ``data.meta`` holds
    ``total_post_count``, the page's sum, and the ``next_token`` of a next page where X sends
    one. Seven days hold about 168 buckets of hours and 10,080 of minutes: ``hour``,
    upstream's default, or ``day`` is the usual choice, and minutes over more than about 14
    hours pass the MCP tool's result cap. Counts older than seven days are those of
    ``count_posts`` (over MCP, the tool ``x_count_posts``), at twice the price. Price: 0.005
    USD a request, every request, since counts are not deduplicated.

    Args:
        query: X's search syntax
            (https://docs.x.com/x-api/posts/search/integrate/operators.md), at most 512
            characters (https://docs.x.com/x-api/posts/counts/introduction.md), e.g.
            ``"from:USDA"`` or ``"from:USDA -is:retweet -is:reply"`` (original posts
            only); longer is refused before the call.
        granularity: The bucket, ``"hour"`` (upstream's default, and this task's),
            ``"day"`` or ``"minute"``.
        next_token: The page to return: pass the ``next_token`` from the previous page's
            ``meta`` (``data.meta.next_token``); ``None``, the default, returns the first
            page. ``meta.request`` keeps it as sent.
        start_time: The oldest time counted, a datetime with a zone within the last seven
            days, e.g. ``"2026-10-27T00:00:00Z"``; ``None`` leaves the range to upstream.
        end_time: The newest time counted, likewise, e.g. ``"2026-10-29T00:00:00Z"``.
        since_id: The post that the count starts from, by its id of up to 19 digits, e.g.
            the ``id`` of a post from ``search_recent_posts`` (over MCP,
            ``x_search_recent_posts``); ``None`` sets no bound.
        until_id: The post that the count ends at, likewise.
    """
    sent = _query(query, RECENT_COUNTS_QUERY_LIMIT)
    answer = await api.get_posts_counts_recent(
        sent,
        granularity=granularity,
        next_token=next_token,
        start_time=start_time,
        end_time=end_time,
        since_id=since_id,
        until_id=until_id,
    )
    request = {
        "query": sent,
        "granularity": Granularity(granularity).value,
        "next_token": next_token,
        "start_time": _when("start_time", start_time),
        "end_time": _when("end_time", end_time),
        "since_id": since_id,
        "until_id": until_id,
    }
    return _result(answer, "getPostsCountsRecent", request)


count_recent_posts = sync(count_recent_posts_async)


async def get_user_owned_lists_async(
    id: str,
    *,
    max_results: int = 10,
    pagination_token: str | None = None,
) -> Result[GetUsersOwnedListsResponse]:
    """Get one page of the X Lists that a user owns, by their ids and names.

    One request (``GET /2/users/{id}/owned_lists``). The Lists are in ``data``, each with
    ``id`` (which ``get_list``, ``get_list_posts`` and ``get_list_members``, over MCP
    ``x_get_list``, ``x_get_list_posts`` and ``x_get_list_members``, take), ``name``,
    ``description``, ``created_at``,
    ``follower_count``, ``member_count`` and ``private``; ``data.meta`` holds ``result_count``
    and the ``next_token`` of the next page, absent on the last. A user id X does not find
    raises ``NotFoundError``. Price: 0.005 USD a List returned, at most 0.50 USD a call
    (https://docs.x.com/x-api/getting-started/pricing.md, List: Read).

    Args:
        id: The user's id, up to 19 digits, from the ``data[].id`` of ``get_users`` (over
            MCP, the tool ``x_get_users``), e.g. ``"2244994945"`` (@XDevelopers).
        max_results: Lists on the page, from 1 to 100, e.g. ``50``. The default is ``10``,
            where X's own is 100, since X bills each List returned: a call without it costs
            at most 0.05 USD and not 0.50 USD.
        pagination_token: The page to return: pass the ``next_token`` from the previous
            page's ``meta`` (``data.meta.next_token``); ``None``, the default, returns the
            first page. ``meta.request`` keeps it as sent.
    """
    answer = await api.get_users_owned_lists(
        id, max_results=max_results, pagination_token=pagination_token, list_fields=LIST_FIELDS
    )
    _absent(f"GET /2/users/{id}/owned_lists", answer.payload)
    request = {
        "id": id,
        "max_results": max_results,
        "pagination_token": pagination_token,
        "list.fields": _values(LIST_FIELDS),
    }
    return _result(answer, "getUsersOwnedLists", request)


get_user_owned_lists = sync(get_user_owned_lists_async)


async def get_list_async(id: str) -> Result[GetListsByIdResponse]:
    """Get one X List by its id: its name, description, creation time and counts.

    One request (``GET /2/lists/{id}``). The List is in ``data``, one object and no list, with
    ``id``, ``name``, ``description``, ``created_at``, ``follower_count``, ``member_count`` and
    ``private``, as ``get_user_owned_lists`` (over MCP, ``x_get_user_owned_lists``) gives each
    List of a user, and without its owner. ``get_list_posts`` and ``get_list_members`` (over MCP,
    ``x_get_list_posts`` and ``x_get_list_members``) take the same id for what it holds. A List
    id X does not find raises ``NotFoundError``. For a List that X withholds, a private one say,
    X's HTTP 200 comes back as sent, without ``data`` and with X's problem in ``errors``.
    Price: 0.005 USD, one List (https://docs.x.com/x-api/getting-started/pricing.md, List: Read).

    Args:
        id: The List's id, up to 19 digits, from the ``data[].id`` of
            ``get_user_owned_lists``, e.g. ``"715919216927322112"`` (a List of
            @XDevelopers').
    """
    answer = await api.get_lists_by_id(id, list_fields=LIST_FIELDS)
    _absent(f"GET /2/lists/{id}", answer.payload)
    request = {"id": id, "list.fields": _values(LIST_FIELDS)}
    return _result(answer, "getListsById", request)


get_list = sync(get_list_async)


async def get_list_posts_async(
    id: str,
    *,
    max_results: int = 10,
    pagination_token: str | None = None,
) -> Result[GetListsPostsResponse]:
    """Get one page of the posts of an X List's members, newest first.

    One request (``GET /2/lists/{id}/tweets``). The posts are in ``data``, each with
    ``id``, ``text``, ``created_at``, ``lang``, ``public_metrics``, ``conversation_id``,
    ``author_id`` and ``edit_history_post_ids``, a reply its ``in_reply_to_user_id``, a
    repost, quote or reply its ``referenced_posts`` (id and type, a repost's ``reposted`` as X
    sends it), and a long post its whole text in ``note_post``; ``data.meta`` holds
    ``result_count`` and the ``next_token`` of the next page, absent on the last. X may return
    fewer posts than ``max_results`` while more exist. A List id X does not find raises
    ``NotFoundError``, and a List whose posts X withholds, a private one say, ``AuthError``
    with X's words. Price: 0.005 USD a post returned, at most 0.50 USD a call
    (https://docs.x.com/x-api/getting-started/pricing.md lists List reads at 0.005 USD a
    resource without saying how a List's posts are billed; counted as posts).

    Args:
        id: The List's id, up to 19 digits, e.g. ``"715919216927322112"`` (a List of
            @XDevelopers').
        max_results: Posts on the page, from 1 to 100, e.g. ``50``. The default is
            ``10``, where X's own is 100, since X bills each post returned: a call
            without it costs at most 0.05 USD and not 0.50 USD.
        pagination_token: The page to return: pass the ``next_token`` from the previous
            page's ``meta`` (``data.meta.next_token``); ``None``, the default, returns the
            newest page. ``meta.request`` keeps it as sent.
    """
    answer = await api.get_lists_posts(
        id, max_results=max_results, pagination_token=pagination_token, post_fields=POST_FIELDS
    )
    _absent(f"GET /2/lists/{id}/tweets", answer.payload)
    _withheld(f"GET /2/lists/{id}/tweets", answer.payload)
    request = {
        "id": id,
        "max_results": max_results,
        "pagination_token": pagination_token,
        "post.fields": _values(POST_FIELDS),
    }
    return _result(answer, "getListsPosts", request)


get_list_posts = sync(get_list_posts_async)


async def get_list_members_async(
    id: str,
    *,
    max_results: int = 10,
    pagination_token: str | None = None,
) -> Result[GetListsMembersResponse]:
    """Get one page of the members of an X List, the users that it holds.

    One request (``GET /2/lists/{id}/members``). The members are in ``data``, each with
    ``id`` (which ``get_user_posts``, over MCP the tool ``x_get_user_posts``, takes),
    ``name``, ``username``, ``created_at``, ``description``, ``location``, ``protected``,
    ``public_metrics`` and ``verified_type``, and without ``url``; ``data.meta`` holds
    ``result_count`` and the ``next_token`` of the next page, absent on the last. A List id
    X does not find raises ``NotFoundError``. For a List that X withholds, a private one say,
    X's HTTP 200 comes back as sent, without ``data`` and with X's problem in ``errors``.
    Price: 0.010 USD a member returned, at most 1.00 USD a call
    (https://docs.x.com/x-api/getting-started/pricing.md lists List reads at 0.005 USD a
    resource without saying how a List's members are billed; counted as users).

    Args:
        id: The List's id, up to 19 digits, e.g. ``"715919216927322112"`` (a List of
            @XDevelopers').
        max_results: Members on the page, from 1 to 100, e.g. ``50``. The default is
            ``10``, where X's own is 100, since X bills each member returned: a call
            without it costs at most 0.10 USD and not 1.00 USD.
        pagination_token: The page to return: pass the ``next_token`` from the previous
            page's ``meta`` (``data.meta.next_token``); ``None``, the default, returns the
            first page. ``meta.request`` keeps it as sent.
    """
    answer = await api.get_lists_members(
        id, max_results=max_results, pagination_token=pagination_token, user_fields=MEMBER_FIELDS
    )
    _absent(f"GET /2/lists/{id}/members", answer.payload)
    request = {
        "id": id,
        "max_results": max_results,
        "pagination_token": pagination_token,
        "user.fields": _values(MEMBER_FIELDS),
    }
    return _result(answer, "getListsMembers", request)


get_list_members = sync(get_list_members_async)


async def get_usage_async(*, days: int = 7) -> Result[GetUsageResponse]:
    """Get the Post usage of the X project the key's app belongs to, by day.

    One request (``GET /2/usage/tweets``) with every usage field. ``data`` holds
    ``project_usage``, the posts read in the billing cycle, ``project_cap``, the cycle's
    cap, ``cap_reset_day``, the day of the month the cycle resets, ``project_id``, and
    the usage by day of the project (``daily_project_usage``) and of each of its client
    apps (``daily_client_app_usage``). It counts posts only, not users or counts
    requests. Price: https://docs.x.com/x-api/getting-started/pricing.md states none for
    this request.

    Args:
        days: The days of usage by day, from 1 to 90, e.g. ``7`` (the default) or ``30``.
    """
    answer = await api.get_usage(days=days, usage_fields=USAGE_FIELDS)
    request = {"days": days, "usage.fields": _values(USAGE_FIELDS)}
    return _result(answer, "getUsage", request)


get_usage = sync(get_usage_async)


async def get_usage_credits_async() -> Result[GetUsageCreditsResponse]:
    """Get the X credits left to spend, in US dollars, before a call that X bills.

    One request (``GET /2/usage/credits``). ``data`` holds ``total_balance``, the dollars that
    can still be spent, never below 0, ``prepaid_balance``, the dollars bought, below 0 where
    use overdrew them, ``free_balance``, the dollars left of free grants, and ``free_grants``,
    each grant's ``amount`` and ``expires_at``, the soonest to expire first; the total is
    ``max(0, prepaid_balance + free_balance)``. The balance is that of the account that pays for
    the key's app. Price: https://docs.x.com/x-api/getting-started/pricing.md states none for
    this request.
    """
    answer = await api.get_usage_credits()
    return _result(answer, "getUsageCredits", {})


get_usage_credits = sync(get_usage_credits_async)
