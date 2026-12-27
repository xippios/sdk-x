"""Query values as the wrappers send them, checked against the OpenAPI document's bounds.

Each helper turns one parameter into the text X takes (a list comma-separated, as the
document's ``style: form`` with ``explode: false`` has it; a time in RFC 3339 with
``Z``) and refuses, before any request, a value outside the bounds the document gives
the parameter (``minItems``, ``maxItems``, ``pattern``, ``enum``, ``uniqueItems``,
``minimum``, ``maximum``, ``minLength``, ``maxLength``), two parameters given where the
document allows "at most one of" them, or two ids in the wrong order where it says one "must
be less than" the other, with ``InvalidRequestError`` naming the parameter and saying that
nothing was sent (conventions §5).

``ID`` and ``USERNAME`` are the ``pattern`` that the document gives every id and every username, and
the wrappers and ``scripts/record_fixture.py`` import them. ``tests/test_api.py`` holds both to the
document (https://github.com/xippios/sdk-x/issues/45).
"""

import re
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from enum import StrEnum

from xippios.core import InvalidRequestError

from xippios.x._client import SOURCE

__all__ = [
    "ID",
    "USERNAME",
    "at_most_one",
    "bounded",
    "chosen",
    "instant",
    "less_than",
    "listed",
    "matching",
    "text",
]

ID = re.compile(r"[0-9]{1,19}")
"""The id of a user, a post or a List, ``^[0-9]{1,19}$`` in the document, for ``fullmatch``."""
USERNAME = re.compile(r"[A-Za-z0-9_]{1,15}")
"""A username without its @, ``^[A-Za-z0-9_]{1,15}$`` in the document, for ``fullmatch``."""


def _refuse(problem: str) -> InvalidRequestError:
    """The refusal of a call as given, ``problem`` its first sentence without the full stop."""
    return InvalidRequestError(f"{problem}. Nothing was sent.", source=SOURCE)


def _items(name: str, values: Sequence[str]) -> list[str]:
    """``values`` as a list, when it is a sequence and not one string.

    A mapping would be sent as its keys, and a generator would be spent before ``meta.request``
    is written from it.
    """
    if isinstance(values, str):
        raise _refuse(f"{name} is a list of values, e.g. [{values!r}], not one string")
    if not isinstance(values, Sequence):
        raise _refuse(f"{name} is a list of values, not one {type(values).__name__}")
    return list(values)


def listed(name: str, values: Sequence[str], *, max_items: int, pattern: re.Pattern[str]) -> str:
    """``values`` comma-separated: between 1 and ``max_items``, each matching ``pattern``.

    Raises:
        InvalidRequestError: ``values`` is no list, empty, too long, or holds a value that is
            not a string or does not match.
    """
    items = _items(name, values)
    if not 1 <= len(items) <= max_items:
        raise _refuse(f"{name} takes 1 to {max_items} values, not {len(items)}")
    wrong = [item for item in items if not isinstance(item, str) or not pattern.fullmatch(item)]
    if wrong:
        raise _refuse(f"{name}: {wrong[0]!r} does not match {pattern.pattern}")
    return ",".join(items)


def matching(name: str, value: str, pattern: re.Pattern[str]) -> str:
    """``value`` when it is a string matching ``pattern``, e.g. a User id for the path.

    Raises:
        InvalidRequestError: ``value`` is not a string or does not match.
    """
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise _refuse(f"{name}: {value!r} does not match {pattern.pattern}")
    return value


def chosen(name: str, values: Sequence[str], valid: Iterable[StrEnum]) -> str:
    """``values``, each one of ``valid``, comma-separated: at least one, none twice.

    ``valid`` is the parameter's enumeration, or those of its members that a task serves.

    Raises:
        InvalidRequestError: ``values`` is no list, empty, repeats a value, or holds one that
            ``valid`` does not; the message lists the valid values.
    """
    known = [member.value for member in valid]
    items: list[str] = []
    for value in _items(name, values):
        if value not in known:
            raise _refuse(f"{name}: {value!r} is not one of {', '.join(known)}")
        if value in items:
            raise _refuse(f"{name}: {str(value)!r} is given twice")
        items.append(str(value))
    if not items:
        raise _refuse(f"{name} takes at least one value")
    return ",".join(items)


def bounded(name: str, value: int, *, low: int, high: int) -> str:
    """``value`` as text, when it lies between ``low`` and ``high``.

    Raises:
        InvalidRequestError: ``value`` is not an integer in that range.
    """
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise _refuse(f"{name} takes an integer from {low} to {high}, not {value!r}")
    return str(value)


def text(name: str, value: str, *, max_length: int | None = None) -> str:
    """``value`` when it is a non-empty string, at most ``max_length`` characters.

    Raises:
        InvalidRequestError: ``value`` is empty or too long.
    """
    if not isinstance(value, str) or not value:
        raise _refuse(f"{name} takes a non-empty string")
    if max_length is not None and len(value) > max_length:
        raise _refuse(f"{name} takes at most {max_length} characters, not {len(value)}")
    return value


def instant(name: str, value: datetime) -> str:
    """``value`` in UTC as RFC 3339 with ``Z``, e.g. ``2026-07-31T00:00:00Z``.

    Seconds when the time has no fraction of a second, else milliseconds
    (``2026-07-31T00:00:00.250Z``), the precision of X's own times.

    Raises:
        InvalidRequestError: ``value`` is not a datetime with a zone.
    """
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise _refuse(
            f"{name} takes a datetime with a zone, e.g. datetime(2026, 7, 31, tzinfo=UTC)"
        )
    moment = value.astimezone(UTC)
    if moment.microsecond:
        return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def at_most_one(**given: object) -> None:
    """Refuse two of ``given`` set where the document says "At most one of" them.

    E.g. ``at_most_one(next_token=..., pagination_token=...)``: the description of
    ``searchPostsRecent``, ``searchPostsAll``, ``getPostsCountsRecent`` and
    ``getPostsCountsAll`` says "At most one of ``pagination_token``, ``next_token`` may be
    provided".

    Raises:
        InvalidRequestError: More than one of ``given`` is not ``None``.
    """
    if sum(value is not None for value in given.values()) > 1:
        raise _refuse(f"give {' or '.join(given)}, not both: at most one may be provided")


def less_than(name: str, value: str | None, other: str, bound: str | None) -> None:
    """Refuse two ids where the document says that ``name`` "must be less than" ``other``.

    E.g. ``less_than("since_id", since_id, "until_id", until_id)``: the description of
    ``getUsersPosts`` says "When both are provided, ``since_id`` must be less than
    ``until_id``". The ids are compared as numbers, each matched against its pattern before;
    ``None`` is an id not given, which nothing is compared with.

    Raises:
        InvalidRequestError: Both are given and ``value`` is not below ``bound``.
    """
    if value is not None and bound is not None and int(value) >= int(bound):
        raise _refuse(f"{name} must be less than {other}: {value!r} is not less than {bound!r}")
