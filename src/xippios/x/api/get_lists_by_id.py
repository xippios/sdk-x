"""``GET /2/lists/{id}``, operation ``getListsById``: one List by its id.

Reference: ``docs/upstream/openapi/openapi.json``, ``paths./2/lists/{id}.get``: ``id``
(``ListId``, ``^[0-9]{1,19}$``), ``list.fields``, ``expansions`` (the
``ListExpansionsParameter``, ``owner_id``) and ``user.fields``, the fields of the owner in
``includes``; the answer ``GetListsByIdResponse``: ``data`` (one ``List``), ``includes`` and
``errors``.

With every ``list.fields`` value and no expansion the List comes without its ``owner_id``
(``docs/upstream/OBSERVED.md``, "The Lists of a user come without their owner"). A List id X does
not find is answered with HTTP 200, a ``resource-not-found`` problem in ``errors`` and no ``data``
(``docs/upstream/OBSERVED.md``, "An unknown id in the path is a 200 without data"), which the
wrapper returns as X sent it. Price: 0.005 USD a List returned, List: Read (``pages/pricing.md``).
Limit: 75 requests in 15 minutes for an app (``pages/rate-limits.md``).
"""

import re
from collections.abc import Sequence

from xippios.core import Answer

from xippios.x._client import client
from xippios.x.api._query import chosen, matching
from xippios.x.models import GetListsByIdResponse, ListExpansion, ListField, UserField

__all__ = ["get_lists_by_id"]

_LIST_ID = re.compile(r"[0-9]{1,19}")


async def get_lists_by_id(
    id: str,
    *,
    list_fields: Sequence[ListField] | None = None,
    expansions: Sequence[ListExpansion] | None = None,
    user_fields: Sequence[UserField] | None = None,
) -> Answer[GetListsByIdResponse]:
    """``getListsById``: one X List by its id.

    Args:
        id: ``id``, the List's id of up to 19 digits, e.g. ``"715919216927322112"`` (a
            List of @XDevelopers').
        list_fields: ``list.fields``, the List fields to return beyond ``id`` and ``name``,
            e.g. ``[ListField.DESCRIPTION, ListField.MEMBER_COUNT]``.
        expansions: ``expansions``, ``[ListExpansion.OWNER_ID]``, which puts the List's
            owner into ``includes``.
        user_fields: ``user.fields``, the fields of the User in ``includes``, e.g.
            ``[UserField.CREATED_AT]``.

    Returns:
        The ``Answer``: in ``payload`` X's answer, the List in ``data``; in
        ``retrieved_at`` when it arrived.

    Raises:
        InvalidRequestError: A value outside the document's bounds, refused before the
            call, or X's HTTP 400.
        AuthError: X refused the key in ``X_API_KEY`` (HTTP 401).
        RateLimitError: A rate limit of X is spent, ``retry_after`` set.
    """
    params: dict[str, str] = {}
    if list_fields is not None:
        params["list.fields"] = chosen("list.fields", list_fields, ListField)
    if expansions is not None:
        params["expansions"] = chosen("expansions", expansions, ListExpansion)
    if user_fields is not None:
        params["user.fields"] = chosen("user.fields", user_fields, UserField)
    path = f"/lists/{matching('id', id, _LIST_ID)}"
    return await client.get_answer(
        path, params=params, parse=GetListsByIdResponse, endpoint="getListsById"
    )
