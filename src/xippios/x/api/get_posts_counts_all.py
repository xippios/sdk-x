"""``GET /2/tweets/counts/all``, operation ``getPostsCountsAll``: post counts over the archive.

Reference: ``docs/upstream/openapi/openapi.json``, ``paths./2/tweets/counts/all.get``:
``query`` (1 to 4,096 characters; ``pages/post-counts.md`` says 1,024 outside Enterprise),
``start_time``, ``end_time`` (RFC 3339), ``since_id`` and ``until_id`` (``^[0-9]{1,19}$``;
the document states no rule between them or with the times), ``next_token`` and
``pagination_token`` ("At most one of ``pagination_token``, ``next_token`` may be provided"),
``granularity`` (``minute``, ``hour``, ``day``; ``hour`` when omitted); the answer
``GetPostsCountsAllResponse``: ``data`` (``start``, ``end``, ``post_count``), ``meta``
(``next_token``, ``total_post_count``). A page spans 31 days, at any granularity
(``pages/post-counts.md``). The document's ``search_count.fields`` is not wrapped: no task
needs it yet. Paging is the caller's: a task returns one page and its token.

The pages run back in time and the buckets of a page forward, the newest ending shortly before
the request, and without ``start_time`` X chooses the range; X answers ``tweet_count`` and
``total_tweet_count``, the page's sum, which the models read as the document's ``post_count`` and
``total_post_count`` (``docs/upstream/OBSERVED.md``, "The buckets of a page of counts run oldest
first", "Archive counts without a start time return the newest page" and "The post counts answer
in the names of the guides"). With ``since_id`` and no ``start_time`` the buckets start at that
post's own creation time, to the second, and the first counts the post itself, where the recent
search since the same id leaves it out (``docs/upstream/OBSERVED.md``, "Archive counts since a post
count the post itself"); no recording holds ``since_id`` beside ``start_time``, nor ``until_id``.
``granularity=week`` is refused before the call, as X refuses it.
Price: 0.010 USD a request, every request, since counts are not deduplicated
(``pages/pricing.md``). Limit: 300 requests in 15 minutes for an app (``pages/rate-limits.md``).
"""

import re
from datetime import datetime

from xippios.core import Answer

from xippios.x._client import client
from xippios.x.api._query import at_most_one, chosen, instant, matching, text
from xippios.x.models import GetPostsCountsAllResponse, Granularity

__all__ = ["get_posts_counts_all"]

_POST_ID = re.compile(r"[0-9]{1,19}")


async def get_posts_counts_all(
    query: str,
    *,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    since_id: str | None = None,
    until_id: str | None = None,
    next_token: str | None = None,
    pagination_token: str | None = None,
    granularity: Granularity | None = None,
) -> Answer[GetPostsCountsAllResponse]:
    """``getPostsCountsAll``: one page of counts of X posts matching a query, by bucket.

    Args:
        query: ``query``, a search query of 1 to 4,096 characters, e.g. ``"from:USDA"``
            or ``"from:USDA -is:retweet -is:reply"``.
        start_time: ``start_time``, the oldest time counted, a datetime with a zone, e.g.
            ``datetime(2026, 7, 31, tzinfo=UTC)``.
        end_time: ``end_time``, the newest time counted, likewise.
        since_id: ``since_id``, the Post id that the count starts from, e.g.
            ``"2128575426490441855"``: without ``start_time`` X starts at that Post's
            creation time and counts it.
        until_id: ``until_id``, the Post id that the count ends at, an id of the same form.
        next_token: ``next_token``, the ``meta.next_token`` of the page before, e.g.
            ``"1jzu9lk96azp0b3x7888hrpw9huhi71ue3rvqfrhj98d"``; give it or
            ``pagination_token``, not both.
        pagination_token: ``pagination_token``, the same token under the other name X
            takes.
        granularity: ``granularity``, ``Granularity.DAY``, ``Granularity.HOUR`` (X's
            default) or ``Granularity.MINUTE``.

    Returns:
        The ``Answer``: in ``payload`` one page, the buckets in ``data``,
        ``meta.total_post_count`` across them and ``meta.next_token`` for the 31 days
        before; in ``retrieved_at`` when it arrived.

    Raises:
        InvalidRequestError: A value outside the document's bounds, both tokens, refused
            before the call, or X's HTTP 400.
        AuthError: X refused the key in ``X_API_KEY`` (HTTP 401).
        RateLimitError: A rate limit of X is spent, ``retry_after`` set.
    """
    params = {"query": text("query", query, max_length=4096)}
    if start_time is not None:
        params["start_time"] = instant("start_time", start_time)
    if end_time is not None:
        params["end_time"] = instant("end_time", end_time)
    if since_id is not None:
        params["since_id"] = matching("since_id", since_id, _POST_ID)
    if until_id is not None:
        params["until_id"] = matching("until_id", until_id, _POST_ID)
    at_most_one(next_token=next_token, pagination_token=pagination_token)
    if next_token is not None:
        params["next_token"] = text("next_token", next_token)
    if pagination_token is not None:
        params["pagination_token"] = text("pagination_token", pagination_token)
    if granularity is not None:
        params["granularity"] = chosen("granularity", [granularity], Granularity)
    return await client.get_answer(
        "/tweets/counts/all",
        params=params,
        parse=GetPostsCountsAllResponse,
        endpoint="getPostsCountsAll",
    )
