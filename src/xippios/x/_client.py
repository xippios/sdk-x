"""The package's one configured ``AsyncClient`` and its error mapping (conventions §6)."""

import json
import time

import httpx
from xippios.core import (
    AsyncClient,
    ClientConfig,
    EnvVar,
    InvalidRequestError,
    KeyAuth,
    NotFoundError,
    RateLimit,
    RateLimitError,
    RetryPolicy,
    XippiosError,
    parse_retry_after,
    request_description,
)
from xippios.core.redaction import register_data_name

from xippios.x._version import __version__

SOURCE = "x"
BASE_URL = "https://api.x.com/2"
API_KEY_ENV = "X_API_KEY"  # pragma: allowlist secret (a variable name, not a key)
ENV_VARS: tuple[EnvVar, ...] = (EnvVar(API_KEY_ENV, secret=True, required=True),)
"""The variables the package reads, for a host (conventions §7; sdk-core ADR-0026, amendment
2026-11-18, point c). An ``EnvVar`` names a variable and reads none; a variable the source reads
beside these joins the list."""
# A self-imposed pace (sdk-core ADR-0033 decision 1): X documents no per-minute limit. For the
# operations this package wraps it documents one window of 15 minutes each, per app
# (docs/upstream/pages/rate-limits.md), and one request a second besides for the archive
# search, which this pace keeps; for others it documents limits of 24 hours and of one second.
# A limit is spent, not rationed (sdk-core ADR-0033 decision 2): classify turns its 429 into
# RateLimitError with retry_after (https://github.com/xippios/sdk-x/pull/3).
RATE_LIMIT = RateLimit(per_minute=60, burst=1)

RATE_LIMIT_WINDOW = 900.0
"""Seconds of X's per-endpoint rate-limit window, 15 minutes (``pages/rate-limits.md``).

The wait ``classify`` gives a 429 whose headers state none that it can read.
"""
BILLING_CYCLE = 31 * 86_400.0
"""Seconds of the longest monthly billing cycle, 31 days: the wait of a ``usage-capped``.

X blocks requests "until the next billing cycle" once a spending limit is reached, and
caps pay-per-usage plans per "monthly billing cycle" (``pages/pricing.md``); its answer
does not say when the cycle starts, so the wait is the longest a cycle can last, and the error
names the task that gives the day, ``get_usage`` with its ``cap_reset_day``
(https://github.com/xippios/sdk-x/issues/44).
"""

_INVALID_REQUEST = frozenset({"invalid-request"})
_NOT_FOUND = frozenset({"resource-not-found"})
_RATE_LIMITED = frozenset({"rate-limit-exceeded"})
_USAGE_CAPPED = frozenset({"usage-capped"})
_SNIPPET = 300

# How the headers of a limit start, the window's and those of 24 hours, the app's and the user's:
# each has -limit, -remaining and -reset (docs/upstream/pages/rate-limits.md).
_WINDOW = "x-rate-limit"
_LIMITS = (_WINDOW, "x-app-limit-24hour", "x-user-limit-24hour")

# X's paging cursors are data, not credentials: core's rule takes ``token`` as a whole word,
# so without these ``meta.request``, a recorded fixture and replay would read them REDACTED.
register_data_name("next_token", source=SOURCE)
register_data_name("pagination_token", source=SOURCE)


def _payload(response: httpx.Response) -> dict[str, object]:
    """The body as a JSON object, else an empty mapping."""
    try:
        payload = json.loads(response.content)
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _problem_type(payload: dict[str, object]) -> str | None:
    """The last segment of the problem's ``type`` URI, e.g. ``"invalid-request"``.

    X writes the URI on either host (``https://api.x.com/2/problems/...``, and
    ``https://api.twitter.com/2/problems/...`` in the OpenAPI document's rule problems),
    so only the segment is compared. A body without ``type`` gives the type of its first
    ``errors`` entry that has one, else ``None``.
    """
    candidates: list[object] = [payload.get("type")]
    errors = payload.get("errors")
    if isinstance(errors, list):
        candidates += [item.get("type") for item in errors if isinstance(item, dict)]
    for value in candidates:
        if isinstance(value, str) and value:
            return value.rstrip("/").rsplit("/", 1)[-1]
    return None


def _details(payload: dict[str, object]) -> str:
    """Upstream's words: ``title``, ``detail`` and each ``errors`` entry's message or detail.

    The entries say what is wrong (``docs/upstream/OBSERVED.md``, "A refused parameter is
    explained in errors and not in the detail").
    """
    parts = [
        str(payload[name])
        for name in ("title", "detail")
        if isinstance(payload.get(name), str) and payload[name]
    ]
    errors = payload.get("errors")
    if isinstance(errors, list):
        for item in errors:
            if not isinstance(item, dict):
                continue
            text = item.get("message") or item.get("detail")
            if isinstance(text, str) and text and text not in parts:
                parts.append(text)
    joined = " ".join("; ".join(parts).split())
    return joined[:_SNIPPET]


def _wait(response: httpx.Response) -> float:
    """Seconds until the limit that blocked the request resets, never negative.

    In the order of ``pages/rate-limits.md``, "Recovery strategy": ``retry-after``, which counts
    to the reset of whichever limit blocked; where it is missing, the latest reset, a Unix
    timestamp, of the limits with no request left; ``x-rate-limit-reset``, the window's, where
    none of them is still to come; and ``RATE_LIMIT_WINDOW`` where no header can be read.
    """
    headers = response.headers
    stated = parse_retry_after(headers.get("retry-after"))
    if stated is not None:
        return stated
    now = time.time()
    waits = {
        name: max(0.0, float(reset) - now)
        for name in _LIMITS
        if (reset := headers.get(f"{name}-reset", "").strip()).isascii() and reset.isdigit()
    }
    spent = [waits[name] for name in waits if headers.get(f"{name}-remaining", "").strip() == "0"]
    if not any(spent) and _WINDOW in waits:
        return waits[_WINDOW]
    return max(spent, default=RATE_LIMIT_WINDOW)


def classify(response: httpx.Response) -> XippiosError | None:
    """X's documented error answers as taxonomy errors, else ``None`` (conventions §5, §6).

    The ``ClientConfig.classify`` hook: it sees every response before core's status
    mapping. X answers an error as ``application/problem+json`` (the OpenAPI document's
    ``Problem``: ``type``, ``title``, ``detail``) or as ``{"errors": [{"code",
    "message"}]}`` (its ``Error``; the 429 of ``pages/rate-limits.md``, ``code: 88``);
    the problem types are those of ``pages/response-codes-and-errors.md``, compared by
    the URI's last segment. A 2xx is never an error here: a 200 that carries ``errors``
    beside ``data`` (the page's "Partial errors") or instead of it
    (``docs/upstream/OBSERVED.md``, "An unknown id in the path is a 200 without data") is
    returned as the page by the wrappers, and the task that names one user or List decides on
    its problems (ADR-0002).

    - A ``usage-capped`` problem, at any 4xx status: ``RateLimitError`` with
      ``retry_after`` ``BILLING_CYCLE``, since the cap holds until the next billing
      cycle, whose start the answer does not give. Its text names the task that gives the
      day, ``get_usage``, over MCP the tool ``x_get_usage``, and its field ``cap_reset_day``,
      as an error that names another task does (conventions §8).
    - A 429, or a ``rate-limit-exceeded`` problem at any 4xx: ``RateLimitError`` with
      ``retry_after`` the seconds until the limit resets, which can be one of 15 minutes or of
      24 hours: X's ``retry-after``, else the latest reset of the limits that are spent, else
      ``RATE_LIMIT_WINDOW`` (900 s). The status is read beside the type, since X sends the
      generic one, ``about:blank`` (``docs/upstream/OBSERVED.md``, "A spent window is refused
      with a 429 of the generic type"). The client waits none of it out: the error reaches the
      caller, who knows when to ask again (sdk-core ADR-0033).
    - A 400, or an ``invalid-request`` problem at any 4xx: ``InvalidRequestError`` with
      upstream's words, since the caller has to change the request (sdk-core ADR-0007).
    - A 404, or a ``resource-not-found`` problem at any 4xx: ``NotFoundError``.
    - Everything else falls through to core's mapping: a 401 or 403 becomes
      ``AuthError`` (the keyless and the wrong-key 401 answer ``Unauthorized``), a 5xx
      ``UpstreamError``.
    """
    status = response.status_code
    if status < 400:
        return None
    payload = _payload(response)
    kind = _problem_type(payload)
    details = _details(payload)
    said = f": {details}" if details else ""
    stop = "" if said.endswith(".") else "."
    where = request_description(response)
    if kind in _USAGE_CAPPED and status < 500:
        return RateLimitError(
            f"X usage cap reached (HTTP {status} from {where}){said}{stop} Requests are "
            "blocked until the next billing cycle: get_usage() gives the day of the month on "
            "which it starts as cap_reset_day (over MCP, the tool x_get_usage), and the "
            "Developer Console shows the cycle and the spending limit.",
            retry_after=BILLING_CYCLE,
            source=SOURCE,
        )
    if status == 429 or (kind in _RATE_LIMITED and status < 500):
        wait = _wait(response)
        return RateLimitError(
            f"X rate limit reached (HTTP {status} from {where}){said}{stop} The limit resets in "
            f"{wait:.0f} s.",
            retry_after=wait,
            source=SOURCE,
        )
    if status == 400 or (kind in _INVALID_REQUEST and status < 500):
        return InvalidRequestError(
            f"X refused the request (HTTP {status} from {where}){said}", source=SOURCE
        )
    if status == 404 or (kind in _NOT_FOUND and status < 500):
        return NotFoundError(f"X found nothing (HTTP {status} from {where}){said}", source=SOURCE)
    return None


config = ClientConfig(
    source=SOURCE,
    version=__version__,
    base_url=BASE_URL,
    rate_limit=RATE_LIMIT,
    # X bills a read, so each is sent once: a second attempt after an answer that was lost on
    # its way could be billed again (sdk-core ADR-0061, decision 10).
    retry=RetryPolicy(max_attempts=1),
    classify=classify,
)

# No QuotaPolicy: one policy per client cannot track X's limits per endpoint, so a 429 is
# answered by classify alone (https://github.com/xippios/sdk-x/pull/3).

# The key is read from the environment on the first request, never at import.
auth = KeyAuth(API_KEY_ENV, location="bearer", source=SOURCE)
client = AsyncClient(config, auth=auth)

__all__ = [
    "API_KEY_ENV",
    "BASE_URL",
    "BILLING_CYCLE",
    "ENV_VARS",
    "RATE_LIMIT",
    "RATE_LIMIT_WINDOW",
    "SOURCE",
    "auth",
    "classify",
    "client",
    "config",
]
