"""``GET /2/users``, operation ``getUsersByIds``: Users by their ids.

Reference: ``docs/upstream/openapi/openapi.json``, ``paths./2/users.get``: ``ids`` (1 to 100,
each a ``UserId``, ``^[0-9]{1,19}$``), ``user.fields``, ``expansions`` (the
``UserExpansionsParameter``) and ``post.fields``, every list comma-separated; the answer
``GetUsersByIdsResponse``: ``data``, ``includes``, ``errors``. The lookup by username's twin, by
the ids that Posts (``author_id``) and List members carry. Price: 0.010 USD a User returned,
0.005 USD a Post in ``includes`` (``pages/pricing.md``). Limit: 300 requests in 15 minutes for an
app (``pages/rate-limits.md``).
"""

import re
from collections.abc import Sequence

from xippios.core import Answer

from xippios.x._client import client
from xippios.x.api._query import chosen, listed
from xippios.x.models import GetUsersByIdsResponse, PostField, UserExpansion, UserField

__all__ = ["get_users_by_ids"]

_USER_ID = re.compile(r"[0-9]{1,19}")


async def get_users_by_ids(
    ids: Sequence[str],
    *,
    user_fields: Sequence[UserField] | None = None,
    expansions: Sequence[UserExpansion] | None = None,
    post_fields: Sequence[PostField] | None = None,
) -> Answer[GetUsersByIdsResponse]:
    """``getUsersByIds``: look up to 100 X users by id, one answer.

    Args:
        ids: ``ids``, 1 to 100 User ids of up to 19 digits, e.g.
            ``["2244994945", "61853389", "19649135"]``.
        user_fields: ``user.fields``, the User fields to return beyond ``id``, ``name``
            and ``username``, e.g. ``[UserField.CREATED_AT, UserField.PUBLIC_METRICS]``.
        expansions: ``expansions``, e.g. ``[UserExpansion.MOST_RECENT_POST_ID]``, which
            puts each User's most recent Post into ``includes``.
        post_fields: ``post.fields``, the fields of the Posts in ``includes``, e.g.
            ``[PostField.CREATED_AT, PostField.LANG]``.

    Returns:
        The ``Answer``: in ``payload`` the page, the Users found in ``data``, the expanded
        Posts in ``includes`` and a ``Problem`` for each id not found in ``errors``; in
        ``retrieved_at`` when it arrived.

    Raises:
        InvalidRequestError: A value outside the document's bounds, refused before the
            call, or X's HTTP 400.
        AuthError: X refused the key in ``X_API_KEY`` (HTTP 401).
        RateLimitError: A rate limit of X is spent, ``retry_after`` set.
    """
    params = {"ids": listed("ids", ids, max_items=100, pattern=_USER_ID)}
    if user_fields is not None:
        params["user.fields"] = chosen("user.fields", user_fields, UserField)
    if expansions is not None:
        params["expansions"] = chosen("expansions", expansions, UserExpansion)
    if post_fields is not None:
        params["post.fields"] = chosen("post.fields", post_fields, PostField)
    return await client.get_answer(
        "/users", params=params, parse=GetUsersByIdsResponse, endpoint="getUsersByIds"
    )
