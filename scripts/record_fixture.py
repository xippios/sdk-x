"""Record one X API v2 exchange into a fixture, X Content rewritten (``/record-fixture``).

Run from the clone or a worktree, the key in the environment through direnv::

    direnv exec . uv run scripts/record_fixture.py <wrapper> <case> key=value ...
    uv run scripts/record_fixture.py get_users_by_usernames wrong_key usernames=FAO --wrong-key

``<wrapper>`` is one of the fifteen endpoint wrappers (``WRAPPERS``); the fixture lands at
``tests/fixtures/<wrapper>/<case>.json`` and is never overwritten. ``key=value`` pairs are
the query parameters under the names the wire takes (``user.fields``, ``expansions``),
sent in the order given; ``id`` of ``get_users_posts``, ``get_users_owned_lists``,
``get_users_followed_lists``, ``get_lists_by_id``, ``get_lists_posts`` and
``get_lists_members`` fills the path.
``--wrong-key`` sends ``Bearer not-a-valid-key`` instead of the key, to record the 401, which
bills nothing. A case named ``rate_limited`` is X's 429 and nothing else (``STATUS_OF_CASE``): an
answer of another status is refused after the request, nothing written, and the refusal gives its
status and its ``x-rate-limit-*`` headers. ``scripts/reach_rate_limit.py`` uses up the limit of
``GET /2/usage/credits`` before such a recording.

The request, the scrub, the checks and the write are core's ``record``
(``xippios.core.testing``, sdk-core ADR-0066), through the package's own client. The script
adds what X's terms and prices ask of this source: the guard on the accounts and the fields
and the estimate before the request, and the rewrite between core's scrub and its write
(``step``).

Spend. Before the request the recorder prints its estimate, an upper bound at the prices
of ``docs/upstream/pages/pricing.md`` in the snapshot that ``docs/upstream/FETCHED.md`` dates:
0.005 USD a post, 0.010 USD a user and 0.005 USD a List returned, a List's posts and members
counted as posts and users, 0.010 USD a ``GET /2/tweets/counts/all`` request and 0.005 USD a
``GET /2/tweets/counts/recent`` request; ``GET /2/usage/tweets`` and ``GET /2/usage/credits``
have no price on the page; a 4xx bills nothing, and a resource read earlier in the same UTC day
is not billed again. A page sent without ``max_results`` is counted at the OpenAPI document's
default, 10 posts of either search, 100 posts or members of a List and 100 Lists of a user,
and a user's posts, for which the document states no default, at its maximum, 100
(https://github.com/xippios/sdk-x/issues/72). Core sends a
recording's request once, so a 5xx spends no second one.

The accounts. Fixtures are recorded from @XDevelopers, @USDA and @FAO only (``ACCOUNTS``,
https://github.com/xippios/sdk-x/pull/3). The recorder's guard covers what a request names,
its usernames, ids and query, and refuses before any request one that names another account:

- ``get_users_by_usernames``: every username in ``usernames`` is one of the three, in any
  letter case. ``--unknown`` admits exactly one other, for the partial-``errors`` case; the
  answer is then refused, nothing written, if it returns a user who is not one of the three.
- ``get_users_by_ids``: every id in ``ids`` is one of the three accounts' ids, as the recorded
  ``get_users_by_usernames`` fixtures give them. ``--unknown`` admits exactly one other, for
  the partial-``errors`` case; the answer is refused if it returns a user who is not one of
  the three.
- ``get_users_posts``, ``get_users_owned_lists`` and ``get_users_followed_lists``: ``id`` is one
  of the three accounts' ids, likewise. ``--unknown`` admits one other id, for the not-found
  case; the answer is refused if it returns posts or Lists. The Lists that one of the three
  follows can be other accounts', which are recorded as a List's members are: their name and
  description rewritten, their ids, owner's id, time, counts and flag as sent.
- ``get_posts_by_ids``: every id in ``ids`` is a post of the three, as the recorded
  fixtures give them: a user's ``most_recent_post_id`` (or ``most_recent_tweet_id``,
  ``pinned_post_id``, ``pinned_tweet_id``) in ``get_users_by_usernames``, a post's ``id``
  in ``get_users_posts``.
- ``get_posts_counts_all`` and ``get_posts_counts_recent``: ``query`` names one of the
  three with ``from:`` and no other account (``from:``, ``to:``, ``retweets_of:`` or
  ``@``). A count carries no X Content, only numbers.
- ``search_posts_recent`` and ``search_posts_all``: ``query`` is ``from:<one of the three>``,
  alone or followed by ``-is:retweet``, ``-is:reply`` or both, operators in lower case, and
  nothing else: a search returns the posts it matches, so a query that admitted any other
  term (``OR``, a keyword, ``lang:``) could bring other accounts' posts. Parentheses are not read:
  terms joined by AND alone narrow ``from:`` however they are grouped, and an unbalanced
  one is the case for X's HTTP 400. Or ``query`` is ``conversation_id:<id>`` alone, the id
  a post of the three as the recorded fixtures give them (as for ``get_posts_by_ids``):
  the conversation a post of theirs started, whose replies, other accounts' among them,
  are recorded as the List's are, every text rewritten, ids, times and metrics as sent
  (https://github.com/xippios/sdk-x/pull/8).
- ``get_lists_by_id``, ``get_lists_posts`` and ``get_lists_members``: ``id`` is one of
  ``LISTS``, Lists owned by one of the three, as ``GET /2/users/{id}/owned_lists`` gave them.
  ``--unknown`` admits one other List id, for the not-found case; the answer is refused if
  it returns the List, posts or users.
- ``get_usage``: no guard; its answer holds the project's usage numbers and ids, no X
  Content.
- ``get_usage_credits``: no guard and no parameter; its answer holds the balance, whose figures
  the rewrite invents (below).

An expansion brings other objects into an answer, and a field can carry values that
describe other accounts. So the recorder also refuses, before any request, every
``expansions``, ``user.fields``, ``post.fields``, ``tweet.fields`` and ``list.fields`` value
outside ``ADMITTED``:

- ``expansions``: ``most_recent_post_id`` alone, which brings a post of the requested user and
  no user object. ``owner_id`` is refused, since it brings the user who owns each List, another
  account where the List is followed. ``referenced_posts`` is refused, since it brings the
  posts a post reposts, quotes or replies to, whoever wrote them
  (https://github.com/xippios/sdk-x/pull/4).
  ``get_posts_by_ids/most_recent_three`` was recorded again without it, and no
  fixture carries another account's object but the two List fixtures, whose members and posts
  are other accounts' by nature (https://github.com/xippios/sdk-x/pull/7), and the
  conversation fixture, whose replies are other accounts' among them (above).
- ``user.fields``: the tasks' ``USER_FIELDS`` with ``id``, ``name``, ``username`` and ``verified``.
  ``url`` is among them, the requested users' own: the user objects of an answer are the
  requested users' only. ``get_lists_members`` is the exception (``NOT_ADMITTED_FOR``):
  its user objects are the List's members, other accounts, whose ``url`` the rewrite does
  not cover, so it refuses ``url``.
- ``post.fields``: the tasks' ``POST_FIELDS`` with ``id`` and ``text``, and the four of
  https://github.com/xippios/sdk-x/issues/24: ``author_id``, ``in_reply_to_user_id`` and
  ``referenced_posts``, ids alone, which the Developer Policy permits, and ``note_post``, the
  whole text of a long post, which the rewrite covers with its entities.
- ``list.fields``: each of the document's seven values, ``name`` and ``description`` the List's
  free text, which the rewrite covers (https://github.com/xippios/sdk-x/issues/27).
- ``tweet.fields``: the same values in the names of the guides, ``referenced_tweets`` and
  ``note_tweet``, as the OpenAPI document gives them for its stream operations and the guide on
  fields writes them (``pages/fields.md``). No operation that the recorder serves names this
  parameter in the document: it is admitted so that a recording can ask for the same page
  under ``tweet.fields`` where X refuses the first three of the four in ``post.fields``
  (https://github.com/xippios/sdk-x/issues/24).

The refusals exclude the values that describe other accounts and that the rewrite does not
cover: ``profile_image_url``, ``entities`` (whose URL entities' ``title``, ``expanded_url``
and ``display_url`` can carry a handle), ``withheld`` and the pinned post ids among them;
they stay refused until the rewrite covers them. The entities of a ``note_post`` (or
``note_tweet``) come with it and are rewritten (below).

The rewrite. X's Developer Agreement, III.A (d), forbids distributing X Content to third
parties beyond what it permits, and the Developer Policy permits Post, Direct Message and
User IDs (``docs/upstream/terms/``). So the recorder rewrites ``text``, ``description``,
and the ``name``, ``username`` and ``location`` of every user other than the recorded
accounts (@XDevelopers, @USDA, @FAO), by key on the ``Fixture`` before the write; counts
stay as sent (https://github.com/xippios/sdk-x/pull/4). The ``Fixture`` is the one that core
scrubbed, without the headers that only identify a request, X's ``x-transaction-id`` among
them. The keys are found at any depth of a JSON response body, ``includes``, ``entities`` and
``errors`` alike:

- every ``text`` (a post's, a ``note_tweet``'s or ``note_post``'s) becomes ``[text
  rewritten]``;
- every ``description`` (a user's bio, a List's) becomes ``[description rewritten]``;
- in every object with a ``username`` (a user, a mention) that is not one of the three,
  in any letter case: ``username`` becomes ``[username rewritten]``, ``name`` ``[name
  rewritten]`` and ``location`` ``[location rewritten]``;
- the ``name`` of every object without a ``username``, a List's whoever owns it, becomes
  ``[name rewritten]`` (https://github.com/xippios/sdk-x/issues/27);
- in the ``entities`` of a ``note_post`` or ``note_tweet``, its hashtags, cashtags, mentions
  and URLs and whatever else X puts there, every string but an ``id`` and the handle of one
  of the three: a ``tag`` becomes ``[tag rewritten]``, a ``url``, ``expanded_url``,
  ``display_url`` or ``unwound_url`` ``[url rewritten]``, a ``description`` and another
  user's ``username`` as above, and any other, a URL's ``title`` say, ``[value rewritten]``.

The balance of ``GET /2/usage/credits`` is the paying account's money, which a public fixture
does not show (https://github.com/xippios/sdk-x/issues/26). In the object that holds its
``total_balance``, every number becomes an invented figure that keeps the document's sums: each
grant's ``amount`` ``INVENTED_GRANT``, ``free_balance`` their sum, ``prepaid_balance``
``INVENTED_PREPAID``, ``total_balance`` ``max(0, prepaid_balance + free_balance)``, and a number
the document does not name 0. A figure is written in the JSON type that X sent it in. The step
hands core each figure that it replaced as it would stand in the written body, its key before it
and the character that closes it after it, ``"prepaid_balance":3.75,``, since core looks for a
replaced value as plain text and the digits of a figure alone stand in any time or id of the
exchange; so core refuses the write where the rewrite left a figure as X sent it
(https://github.com/xippios/sdk-x/issues/97). A figure that X sent as its invented one is not
handed on, as a placeholder is not.

Only text values are rewritten, so every placeholder is a string where a string was, and a
value that is its placeholder already stays. Ids, times, metrics, ``lang``, booleans, enum
values, the three accounts' names, handles, locations and URLs stay as sent, and a grant's
``expires_at``; so does a body
with nothing to rewrite, a counts answer or an error, byte for byte. The rewritten body is
written compact, as X sends it. The step returns each value that it replaced, without the
white space around it, and core refuses the write where one is left in the URL, a header or
the body, a decoded string of it included, the message naming the place and never the value
(ADR-0066, decision 2). A value that only a placeholder holds, the word "rewritten" say, is
refused too. A replaced value that is the handle of one of the three, a hashtag #USDA say, is
not handed to core, since the handle stays as sent in the request's query and in their
objects. The unrewritten body is never written.

Before the rewrite the step prints the length in characters of each ``text`` of the answer,
a ``note_post``'s among them, by its place in the body, and never a text, so that a recording
shows what ``text`` holds for a post whose whole text is longer
(https://github.com/xippios/sdk-x/issues/24).

The key is read from ``X_API_KEY`` inside the script only, for core's
``Scrub(secrets=[key])``, whose verify refuses an exchange that still holds it, and never
printed. Only the status, the method and path, the counts of what the answer holds, the
lengths of its texts and the ``x-rate-limit-*`` headers are printed.
"""

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from xippios.core import KeyAuth
from xippios.core.testing import Fixture, Scrub, fixture_path, fixture_text, record

from xippios.x._client import API_KEY_ENV, SOURCE, auth, client

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
WRONG_KEY = "not-a-valid-key"  # pragma: allowlist secret (a deliberately invalid key)
MAX_FIXTURE_BYTES = 256 * 1024

ACCOUNTS = ("XDevelopers", "USDA", "FAO")
"""The only accounts fixtures are recorded from (https://github.com/xippios/sdk-x/pull/3)."""
_ACCOUNTS = frozenset(name.lower() for name in ACCOUNTS)

PRICE_POST = 0.005
PRICE_USER = 0.010
PRICE_LIST = 0.005
PRICE_COUNTS_ALL = 0.010
PRICE_COUNTS_RECENT = 0.005
"""USD at ``docs/upstream/pages/pricing.md``: Posts: Read, User: Read and List: Read per resource
returned, Counts: All and Counts: Recent per request."""
UNPRICED = frozenset({"get_usage", "get_usage_credits"})
"""Wrappers whose operation ``pages/pricing.md`` gives no price: ``GET /2/usage/tweets`` and
``GET /2/usage/credits``."""

LISTS = {"715919216927322112": "XDevelopers"}
"""The Lists fixtures are recorded from, by id, with the account that owns each.

Read from ``GET /2/users/2244994945/owned_lists`` (@XDevelopers) on the day that the List
fixtures were recorded: the first of the three accounts read, it owned three public Lists. That
answer was not kept; ``get_users_owned_lists/xdevelopers_ten`` holds the List since, among the
Lists that @XDevelopers owns. A List's members are other accounts, whose free text the rewrite
replaces.
"""

PLACEHOLDERS = {
    "text": "[text rewritten]",
    "description": "[description rewritten]",
    "username": "[username rewritten]",
    "name": "[name rewritten]",
    "location": "[location rewritten]",
    "tag": "[tag rewritten]",
    "url": "[url rewritten]",
    "value": "[value rewritten]",
}
"""What the rewrite writes, by key, ``value`` for any other string of a note's entities; each
keeps the value a string."""
INVENTED_PREPAID = 12.5
INVENTED_GRANT = 1.25
"""The figures that the rewrite writes for the balance's prepaid dollars and for each free
grant's, from which the free and the total balance follow (docstring)."""
_BALANCE = "total_balance"
_OF_OTHER_USERS = ("username", "name", "location")
_NOTES = ("note_post", "note_tweet")
_URL_KEYS = frozenset({"url", "expanded_url", "display_url", "unwound_url"})

ADMITTED = {
    "expansions": frozenset({"most_recent_post_id"}),
    "user.fields": frozenset(
        {
            "created_at",
            "description",
            "id",
            "location",
            "name",
            "protected",
            "public_metrics",
            "url",
            "username",
            "verified",
            "verified_type",
        }
    ),
    "post.fields": frozenset(
        {
            "author_id",
            "conversation_id",
            "created_at",
            "id",
            "in_reply_to_user_id",
            "lang",
            "note_post",
            "public_metrics",
            "referenced_posts",
            "text",
        }
    ),
    "list.fields": frozenset(
        {
            "created_at",
            "description",
            "follower_count",
            "id",
            "member_count",
            "name",
            "private",
        }
    ),
    "tweet.fields": frozenset(
        {
            "author_id",
            "conversation_id",
            "created_at",
            "id",
            "in_reply_to_user_id",
            "lang",
            "note_tweet",
            "public_metrics",
            "referenced_tweets",
            "text",
        }
    ),
}
"""The values the recorder sends for these parameters; any other is refused (docstring).

The one expansion brings a post of the requested user and no user object, so an answer's
objects are the requested users' and their posts only, except in the List wrappers'
answers, whose posts and users are the List's members', other accounts, and a
conversation's search, whose replies are other accounts' among them: there
``NOT_ADMITTED_FOR`` refuses ``url`` for ``get_lists_members``, and the field values
admitted carry nothing of other accounts the rewrite leaves but their ids, creation
dates and public metrics, kept as sent (https://github.com/xippios/sdk-x/pull/7).
"""
NOT_ADMITTED_FOR = {"get_lists_members": {"user.fields": frozenset({"url"})}}
"""Values of ``ADMITTED`` a wrapper refuses: a List's members are other accounts, and a
user's ``url`` is admitted for the requested users only (docstring)."""
_POST_ID_FIELDS = (
    "most_recent_post_id",
    "most_recent_tweet_id",
    "pinned_post_id",
    "pinned_tweet_id",
)
STATUS_OF_CASE = {"rate_limited": 429}
"""The HTTP status that the name of a case promises: no other answer is written under it."""
_CASE = re.compile(r"[a-z0-9][a-z0-9_]*")
_ID = re.compile(r"[0-9]{1,19}")


@dataclass(frozen=True)
class Operation:
    """One wrapped operation: its path relative to ``BASE_URL`` and the parameters taken.

    ``params`` are the OpenAPI document's names, the ones that the wrappers send
    (``CLAUDE.md``, Paths, names and errors), and ``tweet.fields``, the guides' name, beside each
    ``post.fields`` (the docstring).
    """

    operation_id: str
    path: str
    params: frozenset[str]


WRAPPERS = {
    "get_users_by_usernames": Operation(
        "getUsersByUsernames",
        "/users/by",
        frozenset({"usernames", "user.fields", "expansions", "post.fields", "tweet.fields"}),
    ),
    "get_posts_by_ids": Operation(
        "getPostsByIds",
        "/tweets",
        frozenset({"ids", "post.fields", "tweet.fields", "expansions", "user.fields"}),
    ),
    "get_users_posts": Operation(
        "getUsersPosts",
        "/users/{id}/tweets",
        frozenset(
            {
                "id",
                "max_results",
                "pagination_token",
                "start_time",
                "end_time",
                "since_id",
                "until_id",
                "exclude",
                "post.fields",
                "tweet.fields",
                "expansions",
                "user.fields",
            }
        ),
    ),
    "get_posts_counts_all": Operation(
        "getPostsCountsAll",
        "/tweets/counts/all",
        frozenset(
            {
                "query",
                "start_time",
                "end_time",
                "since_id",
                "until_id",
                "next_token",
                "pagination_token",
                "granularity",
            }
        ),
    ),
    "search_posts_recent": Operation(
        "searchPostsRecent",
        "/tweets/search/recent",
        frozenset(
            {
                "query",
                "max_results",
                "next_token",
                "pagination_token",
                "start_time",
                "end_time",
                "since_id",
                "until_id",
                "sort_order",
                "post.fields",
                "tweet.fields",
                "expansions",
                "user.fields",
            }
        ),
    ),
    "search_posts_all": Operation(
        "searchPostsAll",
        "/tweets/search/all",
        frozenset(
            {
                "query",
                "max_results",
                "next_token",
                "pagination_token",
                "start_time",
                "end_time",
                "since_id",
                "until_id",
                "sort_order",
                "post.fields",
                "tweet.fields",
                "expansions",
                "user.fields",
            }
        ),
    ),
    "get_posts_counts_recent": Operation(
        "getPostsCountsRecent",
        "/tweets/counts/recent",
        frozenset(
            {
                "query",
                "start_time",
                "end_time",
                "since_id",
                "until_id",
                "next_token",
                "pagination_token",
                "granularity",
            }
        ),
    ),
    "get_lists_by_id": Operation(
        "getListsById",
        "/lists/{id}",
        frozenset({"id", "list.fields", "expansions", "user.fields"}),
    ),
    "get_lists_posts": Operation(
        "getListsPosts",
        "/lists/{id}/tweets",
        frozenset(
            {
                "id",
                "max_results",
                "pagination_token",
                "post.fields",
                "tweet.fields",
                "expansions",
                "user.fields",
            }
        ),
    ),
    "get_lists_members": Operation(
        "getListsMembers",
        "/lists/{id}/members",
        frozenset(
            {
                "id",
                "max_results",
                "pagination_token",
                "user.fields",
                "expansions",
                "post.fields",
                "tweet.fields",
            }
        ),
    ),
    "get_usage": Operation("getUsage", "/usage/tweets", frozenset({"days", "usage.fields"})),
    "get_users_by_ids": Operation(
        "getUsersByIds",
        "/users",
        frozenset({"ids", "user.fields", "expansions", "post.fields", "tweet.fields"}),
    ),
    "get_users_owned_lists": Operation(
        "getUsersOwnedLists",
        "/users/{id}/owned_lists",
        frozenset(
            {"id", "max_results", "pagination_token", "list.fields", "expansions", "user.fields"}
        ),
    ),
    "get_users_followed_lists": Operation(
        "getUsersFollowedLists",
        "/users/{id}/followed_lists",
        frozenset(
            {"id", "max_results", "pagination_token", "list.fields", "expansions", "user.fields"}
        ),
    ),
    "get_usage_credits": Operation("getUsageCredits", "/usage/credits", frozenset()),
}
"""The fifteen wrappers the recorder serves; any other is refused."""
_SEARCH_WRAPPERS = ("search_posts_recent", "search_posts_all")
_LIST_WRAPPERS = ("get_lists_by_id", "get_lists_posts", "get_lists_members")
_USER_LISTS_WRAPPERS = ("get_users_owned_lists", "get_users_followed_lists")


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """The command line: wrapper, case, query parameters and the two options."""
    parser = argparse.ArgumentParser(
        prog="record_fixture.py",
        description="Record one X API v2 request as a test fixture, X Content rewritten.",
    )
    parser.add_argument("wrapper", help=f"one of {', '.join(WRAPPERS)}")
    parser.add_argument("case", help="fixture name, e.g. three_accounts")
    parser.add_argument(
        "params", nargs="*", metavar="key=value", help="query parameters, e.g. usernames=USDA"
    )
    parser.add_argument(
        "--wrong-key", action="store_true", help=f"send Bearer {WRONG_KEY} instead of the key"
    )
    parser.add_argument(
        "--unknown",
        action="store_true",
        help=(
            "admit one username, user id or List id outside the three accounts and LISTS, "
            "for an error case"
        ),
    )
    args = parser.parse_intermixed_args(argv)
    if not _CASE.fullmatch(args.case):
        parser.error(f"case {args.case!r}: use lower-case letters, digits and underscores")
    if any("=" not in item for item in args.params):
        parser.error("parameters are key=value")
    args.params = {key: value for key, _, value in (item.partition("=") for item in args.params)}
    return args


def _csv(value: str | None) -> list[str]:
    return [item for item in (value or "").split(",") if item]


def _bodies(wrapper: str) -> Iterator[Any]:
    """The decoded response bodies of the recorded fixtures of ``wrapper``."""
    for path in sorted((FIXTURES / wrapper).glob("*.json")):
        fixture = json.loads(path.read_text(encoding="utf-8"))
        try:
            yield json.loads(fixture["response"]["body"])
        except (KeyError, TypeError, ValueError):
            continue


def _three(node: Any) -> bool:
    return isinstance(node, dict) and str(node.get("username", "")).lower() in _ACCOUNTS


def account_ids() -> frozenset[str]:
    """The three accounts' user ids, as the recorded ``get_users_by_usernames`` give them."""
    ids: set[str] = set()
    for body in _bodies("get_users_by_usernames"):
        users = body.get("data") if isinstance(body, dict) else None
        for user in users if isinstance(users, list) else []:
            if _three(user) and isinstance(user.get("id"), str):
                ids.add(user["id"])
    return frozenset(ids)


def account_post_ids() -> frozenset[str]:
    """Post ids of the three accounts, as the recorded fixtures give them."""
    ids: set[str] = set()
    for body in _bodies("get_users_by_usernames"):
        users = body.get("data") if isinstance(body, dict) else None
        for user in users if isinstance(users, list) else []:
            if _three(user):
                ids.update(str(user[name]) for name in _POST_ID_FIELDS if user.get(name))
    for body in _bodies("get_users_posts"):
        posts = body.get("data") if isinstance(body, dict) else None
        for post in posts if isinstance(posts, list) else []:
            if isinstance(post, dict) and isinstance(post.get("id"), str):
                ids.add(post["id"])
    return frozenset(ids)


_USER_OPERAND = re.compile(r"(?i)(?:\b(from|to|retweets_of):\s*|@)([A-Za-z0-9_]+)")
_SEARCH_FROM = re.compile(r"from:([A-Za-z0-9_]{1,15})")
_SEARCH_NARROWING = frozenset({"-is:retweet", "-is:reply"})
_SEARCH_CONVERSATION = re.compile(r"conversation_id:([0-9]{1,19})")


def search_query_admitted(query: str) -> bool:
    """``from:<one of the three>`` and two narrowings, or a conversation of theirs (docstring).

    The narrowings are ``-is:retweet`` and ``-is:reply``; the conversation is
    ``conversation_id:<a post of the three>`` alone.
    Parentheses are read as spaces in a ``from:`` query: these terms joined by AND narrow
    ``from:`` however they are grouped, and an unbalanced parenthesis is X's HTTP 400. A
    conversation's query is the operator and the id, nothing else.
    """
    conversation = _SEARCH_CONVERSATION.fullmatch(query)
    if conversation is not None:
        return conversation.group(1) in account_post_ids()
    first, *rest = query.replace("(", " ").replace(")", " ").split() or [""]
    found = _SEARCH_FROM.fullmatch(first)
    return (
        found is not None
        and found.group(1).lower() in _ACCOUNTS
        and all(term in _SEARCH_NARROWING for term in rest)
    )


def refusal(wrapper: str, params: dict[str, str], *, unknown: bool) -> str | None:
    """Why the request must not be sent, else ``None`` (the three accounts, the names)."""
    operation = WRAPPERS.get(wrapper)
    if operation is None:
        return f"{wrapper!r} is not one of the fifteen wrappers ({', '.join(WRAPPERS)})"
    stray = sorted(set(params) - operation.params)
    if stray:
        taken = ", ".join(sorted(operation.params))
        return f"{wrapper} takes no {', '.join(stray)}; it takes {taken}"
    for name, values in ADMITTED.items():
        admitted = values - NOT_ADMITTED_FOR.get(wrapper, {}).get(name, frozenset())
        refused = [value for value in _csv(params.get(name)) if value not in admitted]
        if refused:
            return (
                f"{name} {', '.join(refused)} is refused: it may bring other accounts' objects "
                f"or values the rewrite does not cover; {name} admits {', '.join(sorted(admitted))}"
            )
    if wrapper == "get_users_by_usernames":
        others = [name for name in _csv(params.get("usernames")) if name.lower() not in _ACCOUNTS]
        if len(others) > (1 if unknown else 0):
            return (
                f"usernames are recorded for {', '.join(ACCOUNTS)} only; --unknown admits one "
                f"other, for an error case, and {len(others)} were given"
            )
    if wrapper == "get_users_by_ids":
        ids = _csv(params.get("ids"))
        if not ids or not all(_ID.fullmatch(user_id) for user_id in ids):
            return "get_users_by_ids needs ids=<user ids of up to 19 digits, comma-separated>"
        others = [user_id for user_id in ids if user_id not in account_ids()]
        if len(others) > (1 if unknown else 0):
            return (
                f"ids are recorded for {', '.join(ACCOUNTS)} only; --unknown admits one other, "
                f"for an error case, and {len(others)} were given"
            )
    if wrapper in ("get_users_posts", *_USER_LISTS_WRAPPERS):
        user_id = params.get("id", "")
        if not _ID.fullmatch(user_id):
            return f"{wrapper} needs id=<a user id of up to 19 digits>"
        if user_id not in account_ids() and not unknown:
            return (
                f"id is not one of the user ids of {', '.join(ACCOUNTS)} in the recorded "
                "get_users_by_usernames fixtures; --unknown admits another, for an error case"
            )
    if wrapper == "get_posts_by_ids":
        known = account_post_ids()
        others = [post_id for post_id in _csv(params.get("ids")) if post_id not in known]
        if others:
            return (
                f"ids are recorded for posts of {', '.join(ACCOUNTS)} only, as the recorded "
                f"fixtures give them; {len(others)} of the ids are not among them"
            )
    if wrapper in ("get_posts_counts_all", "get_posts_counts_recent"):
        operands = _USER_OPERAND.findall(params.get("query", ""))
        named = {name.lower() for _, name in operands}
        froms = {name.lower() for operator, name in operands if operator.lower() == "from"}
        if not froms or not named <= _ACCOUNTS:
            return f"query names one of {', '.join(ACCOUNTS)} with from: and no other account"
    if wrapper in _SEARCH_WRAPPERS and not search_query_admitted(params.get("query", "")):
        return (
            f"query is from:<one of {', '.join(ACCOUNTS)}>, alone or with -is:retweet and "
            "-is:reply, or conversation_id:<a post of theirs in the recorded fixtures>, and "
            "nothing else: a search returns the posts it matches"
        )
    if wrapper in _LIST_WRAPPERS:
        list_id = params.get("id", "")
        if not _ID.fullmatch(list_id):
            return f"{wrapper} needs id=<a List id of up to 19 digits>"
        if list_id not in LISTS and not unknown:
            return (
                f"id is not one of the Lists of {', '.join(ACCOUNTS)} in LISTS "
                f"({', '.join(LISTS)}); --unknown admits another, for an error case"
            )
    return None


def estimate(wrapper: str, params: dict[str, str], *, wrong_key: bool) -> tuple[float, list[str]]:
    """The spend's upper bound in USD, and the expansions the bound does not count.

    ``get_usage`` and ``get_usage_credits`` are 0.0: ``pages/pricing.md`` states no price for
    them (``UNPRICED``).
    """
    if wrong_key or wrapper in UNPRICED:
        return 0.0, []
    if wrapper == "get_posts_counts_all":
        return PRICE_COUNTS_ALL, []
    if wrapper == "get_posts_counts_recent":
        return PRICE_COUNTS_RECENT, []
    if wrapper == "get_lists_by_id":
        return PRICE_LIST, []
    expansions = set(_csv(params.get("expansions")))
    uncounted: list[str] = []
    if wrapper in _USER_LISTS_WRAPPERS:
        return int(params.get("max_results", "100")) * PRICE_LIST, []  # the document's default
    if wrapper in ("get_users_by_usernames", "get_users_by_ids", "get_lists_members"):
        if wrapper == "get_users_by_usernames":
            users = len(_csv(params.get("usernames")))
        elif wrapper == "get_users_by_ids":
            users = len(_csv(params.get("ids")))
        else:
            users = int(params.get("max_results", "100"))  # the document's default
        cost = users * PRICE_USER
        for expansion in sorted(expansions):
            if expansion in _POST_ID_FIELDS:
                cost += users * PRICE_POST
            else:
                uncounted.append(expansion)
        return cost, uncounted
    if wrapper == "get_posts_by_ids":
        posts = len(_csv(params.get("ids")))
    elif wrapper == "get_lists_posts":
        posts = int(params.get("max_results", "100"))  # the document's default
    elif wrapper == "get_users_posts":
        posts = int(params.get("max_results", "100"))  # no default stated: the document's maximum
    else:
        posts = int(params.get("max_results", "10"))  # the document's default
    cost = posts * PRICE_POST
    for expansion in sorted(expansions):
        if expansion in ("referenced_posts", "referenced_tweets.id"):
            cost += 2 * posts * PRICE_POST  # a reply that quotes references two posts
        elif expansion in ("author_id", "in_reply_to_user_id"):
            cost += posts * PRICE_USER
        else:
            uncounted.append(expansion)
    return cost, uncounted


def _replace(key: str, value: str, replaced: list[str]) -> str:
    """The placeholder of ``key`` for ``value``, which goes into ``replaced`` unless it is one."""
    placeholder = PLACEHOLDERS[key]
    if value != placeholder and value.strip().lower() not in _ACCOUNTS:
        replaced.append(value.strip())
    return placeholder


def _entities(node: Any, replaced: list[str]) -> Any:
    """A note's ``entities`` with every string rewritten but an ``id`` and a handle of the three."""
    if isinstance(node, list):
        return [_entities(item, replaced) for item in node]
    if not isinstance(node, dict):
        return node
    result: dict[str, Any] = {}
    for key, value in node.items():
        if not isinstance(value, str):
            result[key] = _entities(value, replaced)
        elif key == "id" or (key == "username" and value.lower() in _ACCOUNTS):
            result[key] = value
        elif key in _URL_KEYS:
            result[key] = _replace("url", value, replaced)
        else:
            result[key] = _replace(key if key in PLACEHOLDERS else "value", value, replaced)
    return result


def _figure(value: Any) -> bool:
    """Whether ``value`` is a figure of the balance: a number, or a string that reads as one."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return False
    if isinstance(value, str):
        try:
            float(value)
        except ValueError:
            return False
    return True


def _invented(value: float | str, figures: dict[str, float], key: str) -> float | str:
    """The figure that ``figures`` gives ``key``, else 0, in the JSON type of ``value``."""
    figure = figures.get(key, 0)
    return str(figure) if isinstance(value, str) else figure


def _figures(node: Any, figures: dict[str, float], key: str = "") -> Any:
    """``node`` with each figure invented (``_invented``)."""
    if isinstance(node, dict):
        return {name: _figures(value, figures, name) for name, value in node.items()}
    if isinstance(node, list):
        return [_figures(item, figures, key) for item in node]
    return _invented(node, figures, key) if _figure(node) else node


def _json(value: Any) -> str:
    """``value`` as the rewritten body writes it, compact (``rewrite``)."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _sent(
    node: Any, figures: dict[str, float], key: str = "", before: str = "", after: str = ""
) -> list[str]:
    """Each figure of ``node`` that the rewrite replaces, as it would stand in the written body.

    A figure stands with its key before it and the character that closes it after it,
    ``"prepaid_balance":3.75,``, or in a list with the characters around it, since core looks
    for a replaced value as plain text and the digits of a figure alone stand in any time or id.
    It is read from the balance as X sent it, so that core finds a figure that the rewrite left.
    A figure that X sent as its invented one stands so in the written body and is left out, as a
    placeholder is (``_replace``).
    """
    if isinstance(node, dict):
        last = len(node) - 1
        return [
            found
            for i, (name, value) in enumerate(node.items())
            for found in _sent(value, figures, name, f"{_json(name)}:", "}" if i == last else ",")
        ]
    if isinstance(node, list):
        last = len(node) - 1
        return [
            found
            for i, item in enumerate(node)
            for found in _sent(item, figures, key, "," if i else "[", "]" if i == last else ",")
        ]
    if not _figure(node):
        return []
    sent = f"{before}{_json(node)}{after}"
    invented = f"{before}{_json(_invented(node, figures, key))}{after}"
    return [] if sent == invented else [sent]


def _balance(node: dict[str, Any], replaced: list[str]) -> dict[str, Any]:
    """The balance with every figure invented, the document's sums kept (docstring).

    Each figure that it replaced is appended to ``replaced`` as ``_sent`` gives it.
    """
    grants = node.get("free_grants")
    free = INVENTED_GRANT * (len(grants) if isinstance(grants, list) else 0)
    figures = {
        "amount": INVENTED_GRANT,
        "free_balance": free,
        "prepaid_balance": INVENTED_PREPAID,
        _BALANCE: max(0.0, INVENTED_PREPAID + free),
    }
    replaced += _sent(node, figures)
    return {key: _figures(value, figures, key) for key, value in node.items()}


def _rewrite(node: Any, replaced: list[str]) -> Any:
    """``node`` with the rewrite applied, each value that it replaced appended to ``replaced``."""
    if isinstance(node, list):
        return [_rewrite(item, replaced) for item in node]
    if not isinstance(node, dict):
        return node
    if _BALANCE in node:
        return _balance(node, replaced)
    has_username = isinstance(node.get("username"), str)
    other = has_username and node["username"].lower() not in _ACCOUNTS
    result: dict[str, Any] = {}
    for key, value in node.items():
        rewritten = (
            key in ("text", "description")
            or (other and key in _OF_OTHER_USERS)
            or (key == "name" and not has_username)
        )
        if rewritten and isinstance(value, str):
            result[key] = _replace(key, value, replaced)
        elif key in _NOTES and isinstance(value, dict):
            note = _rewrite({k: v for k, v in value.items() if k != "entities"}, replaced)
            if "entities" in value:
                note["entities"] = _entities(value["entities"], replaced)
            result[key] = {k: note[k] for k in value}
        else:
            result[key] = _rewrite(value, replaced)
    return result


def text_lengths(node: Any, place: str = "") -> list[tuple[str, int]]:
    """Each ``text`` string of a decoded body by its place, and its length in characters.

    The place reads as ``data[0].note_post.text``; the text itself is never returned.
    """
    if isinstance(node, list):
        return [
            found for i, item in enumerate(node) for found in text_lengths(item, f"{place}[{i}]")
        ]
    if not isinstance(node, dict):
        return []
    found: list[tuple[str, int]] = []
    for key, value in node.items():
        where = f"{place}.{key}" if place else key
        if key == "text" and isinstance(value, str):
            found.append((where, len(value)))
        else:
            found += text_lengths(value, where)
    return found


def rewrite(fixture: Fixture) -> tuple[Fixture, list[str]]:
    """The rewrite on ``fixture``: the rewritten fixture and each value that it replaced.

    The values are given without the white space around them, which a copy elsewhere in the
    answer need not have. A body that is not JSON, or holds nothing to rewrite, is kept as
    sent, byte for byte.
    """
    try:
        decoded = json.loads(fixture.response.body)
    except ValueError:
        return fixture, []
    replaced: list[str] = []
    rewritten = _rewrite(decoded, replaced)
    if rewritten == decoded:
        return fixture, []
    response = fixture.response.model_copy(update={"body": _json(rewritten)})
    return fixture.model_copy(update={"response": response}), replaced


def unknown_answered(wrapper: str, fixture: Fixture) -> str | None:
    """Why an answer to ``--unknown`` must not be written: it found someone; else ``None``."""
    try:
        body = json.loads(fixture.response.body)
    except ValueError:
        return None
    data = body.get("data") if isinstance(body, dict) else None
    if wrapper == "get_users_by_usernames":
        users = data if isinstance(data, list) else []
        if any(not _three(user) for user in users):
            return "the unknown username belongs to an account"
    if wrapper == "get_users_by_ids":
        users = data if isinstance(data, list) else []
        if any(not _three(user) for user in users):
            return "the unknown id belongs to an account"
    if wrapper in _USER_LISTS_WRAPPERS and data:
        return "the unknown id owns or follows Lists"
    if wrapper == "get_users_posts" and data:
        return "the unknown id has posts"
    if wrapper in _LIST_WRAPPERS and data:
        return "the unknown List id names a List that X has"
    return None


def limits(fixture: Fixture) -> list[str]:
    """The ``x-rate-limit-*`` headers of the answer, each as ``name: value``."""
    headers = {name.lower(): value for name, value in fixture.response.headers}
    return [
        f"{name}: {headers[name]}" for name in sorted(headers) if name.startswith("x-rate-limit")
    ]


def step(
    wrapper: str, *, unknown: bool, case: str = ""
) -> Callable[[Fixture], tuple[Fixture, list[str]]]:
    """The step that core's ``record`` runs on the scrubbed fixture, before its write.

    It prints the length of each ``text`` (``text_lengths``), rewrites (``rewrite``) and gives
    core each value that it replaced, the credit balance's figures among them (``_sent``), which
    core then looks for in what it would write. A replaced value that is the handle of one of
    the three accounts, a hashtag #USDA say, is kept from core: the handle stands as sent in the
    request's query and in the three's own objects, so core would refuse every such write
    (https://github.com/xippios/sdk-x/issues/97). It refuses, with ``ValueError``, an answer of
    another status than the name of ``case`` promises (``STATUS_OF_CASE``), an answer to
    ``--unknown`` that found someone and a fixture over ``MAX_FIXTURE_BYTES``.
    """

    def run(fixture: Fixture) -> tuple[Fixture, list[str]]:
        status = STATUS_OF_CASE.get(case, fixture.response.status)
        if fixture.response.status != status:
            answered = ", ".join([f"HTTP {fixture.response.status}", *limits(fixture)])
            raise ValueError(
                f"a case {case} is recorded from HTTP {status} alone, and X answered {answered}"
            )
        found = unknown_answered(wrapper, fixture) if unknown else None
        if found:
            raise ValueError(found)
        try:
            lengths = text_lengths(json.loads(fixture.response.body))
        except ValueError:
            lengths = []
        if lengths:
            listed = ", ".join(f"{place} {length}" for place, length in lengths)
            print(f"text lengths before the rewrite: {listed}")  # noqa: T201
        rewritten, replaced = rewrite(fixture)
        if len(fixture_text(rewritten).encode("utf-8")) > MAX_FIXTURE_BYTES:
            raise ValueError("the fixture is over 256 KiB; narrow the request")
        return rewritten, replaced

    return run


def _summary(fixture: Fixture) -> str:
    """Counts of what the fixture holds, and the rate-limit headers; never content."""
    parts = [f"HTTP {fixture.response.status}"]
    try:
        body = json.loads(fixture.response.body)
    except ValueError:
        body = None
    if isinstance(body, dict):
        for name in ("data", "errors"):
            if isinstance(body.get(name), list):
                parts.append(f"{name}: {len(body[name])}")
        includes = body.get("includes")
        if isinstance(includes, dict):
            parts += [f"includes.{k}: {len(v)}" for k, v in includes.items() if isinstance(v, list)]
    parts += limits(fixture)
    marked = sum(fixture.response.body.count(text) for text in PLACEHOLDERS.values())
    return ", ".join([*parts, f"{marked} values rewritten"])


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse before the request, or print the estimate and record; the exit status."""
    args = parse_args(argv)
    refused = refusal(args.wrapper, args.params, unknown=args.unknown)
    if refused:
        print(f"not recorded: {refused}")  # noqa: T201
        return 1
    operation = WRAPPERS[args.wrapper]
    path = fixture_path(FIXTURES, args.wrapper, args.case)
    if path.exists():
        print(f"not recorded: {path.relative_to(ROOT)} exists; fixtures are recorded once")  # noqa: T201
        return 1
    params = dict(args.params)
    request_path = operation.path.format(id=params.pop("id", ""))
    cost, uncounted = estimate(args.wrapper, args.params, wrong_key=args.wrong_key)
    note = f" plus the expansions it does not count ({', '.join(uncounted)})" if uncounted else ""
    if args.wrapper in UNPRICED and not args.wrong_key:
        print(  # noqa: T201
            f"estimate: no price; docs/upstream/pages/pricing.md states none for GET "
            f"/2{operation.path}"
        )
    else:
        print(  # noqa: T201
            f"estimate: at most {cost:.3f} USD{note} (docs/upstream/pages/pricing.md; a 4xx "
            "bills nothing; a resource read earlier this UTC day is not billed again)"
        )
    key = os.environ.get(API_KEY_ENV, "")
    if not key and not args.wrong_key:
        print(f"not recorded: {API_KEY_ENV} is not set")  # noqa: T201
        return 1
    wrong = KeyAuth(API_KEY_ENV, location="bearer", key=WRONG_KEY, source=SOURCE)
    try:
        fixture = record(
            client,
            request_path,
            path,
            params=params,
            scrub=Scrub(secrets=[key] if key else []),
            auth=wrong if args.wrong_key else auth,
            rewrite=step(args.wrapper, unknown=args.unknown, case=args.case),
        )
    except ValueError as refused_after_the_request:  # names the place, never a value
        print(  # noqa: T201
            f"not written {path.relative_to(ROOT)}, though the request was sent: "
            f"{refused_after_the_request}"
        )
        return 1
    print(f"GET /2{request_path}: {_summary(fixture)}")  # noqa: T201
    print(f"written {path.relative_to(ROOT)}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
