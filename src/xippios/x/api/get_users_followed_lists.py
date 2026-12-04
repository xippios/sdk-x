"""``GET /2/users/{id}/followed_lists``, operation ``getUsersFollowedLists``: Lists followed.

Reference: ``docs/upstream/openapi/openapi.json``, ``paths./2/users/{id}/followed_lists.get``:
``id`` (``UserId``, ``^[0-9]{1,19}$``), ``max_results`` (1 to 100, 100 when omitted),
``pagination_token`` ("A 64-bit signed integer.", a string the document does not bound, sent as
given unless it is empty), ``list.fields``, ``expansions`` (the ``ListExpansionsParameter``,
``owner_id``) and ``user.fields``, the fields of the owners in ``includes``; the answer
``GetUsersFollowedListsResponse``: ``data`` (``List``), ``includes``, ``errors``, ``meta``
(``result_count``, ``next_token``, ``previous_token``). Paging is the caller's: a task returns
one page and its token. A List that the User follows can be another User's.

Price: 0.005 USD a List returned, List: Read (``pages/pricing.md``). Limit: ``pages/rate-limits.md``
names this read in no table.
"""

import re
from collections.abc import Sequence

from xippios.core import Answer

from xippios.x._client import client
from xippios.x.api._query import bounded, chosen, matching, text
from xippios.x.models import GetUsersFollowedListsResponse, ListExpansion, ListField, UserField

__all__ = ["get_users_followed_lists"]

_USER_ID = re.compile(r"[0-9]{1,19}")


async def get_users_followed_lists(
    id: str,
    *,
    max_results: int | None = None,
    pagination_token: str | None = None,
    list_fields: Sequence[ListField] | None = None,
    expansions: Sequence[ListExpansion] | None = None,
    user_fields: Sequence[UserField] | None = None,
) -> Answer[GetUsersFollowedListsResponse]:
    """``getUsersFollowedLists``: one page of the X Lists that a user follows.

    Args:
        id: ``id``, the User's id of up to 19 digits, e.g. ``"2244994945"`` (@XDevelopers).
        max_results: ``max_results``, Lists per page from 1 to 100, e.g. ``10``; X's
            default, 100, when omitted.
        pagination_token: ``pagination_token``, the ``meta.next_token`` of the page
            before, sent as given.
        list_fields: ``list.fields``, the List fields to return beyond ``id`` and ``name``,
            e.g. ``[ListField.DESCRIPTION, ListField.MEMBER_COUNT]``.
        expansions: ``expansions``, ``[ListExpansion.OWNER_ID]``, which puts each List's
            owner into ``includes``.
        user_fields: ``user.fields``, the fields of the Users in ``includes``, e.g.
            ``[UserField.CREATED_AT]``.

    Returns:
        The ``Answer``: in ``payload`` one page, the Lists in ``data`` and
        ``meta.next_token`` for the next page; in ``retrieved_at`` when it arrived.

    Raises:
        InvalidRequestError: A value outside the document's bounds, refused before the
            call, or X's HTTP 400.
        AuthError: X refused the key in ``X_API_KEY`` (HTTP 401), or the app (HTTP 403,
            ``client-not-enrolled``), as it answered the recorded request
            (``docs/upstream/OBSERVED.md``, "The Lists that a user follows are refused to the
            app's Bearer Token").
        RateLimitError: A rate limit of X is spent, ``retry_after`` set.
    """
    params: dict[str, str] = {}
    if max_results is not None:
        params["max_results"] = bounded("max_results", max_results, low=1, high=100)
    if pagination_token is not None:
        params["pagination_token"] = text("pagination_token", pagination_token)
    if list_fields is not None:
        params["list.fields"] = chosen("list.fields", list_fields, ListField)
    if expansions is not None:
        params["expansions"] = chosen("expansions", expansions, ListExpansion)
    if user_fields is not None:
        params["user.fields"] = chosen("user.fields", user_fields, UserField)
    path = f"/users/{matching('id', id, _USER_ID)}/followed_lists"
    return await client.get_answer(
        path, params=params, parse=GetUsersFollowedListsResponse, endpoint="getUsersFollowedLists"
    )
