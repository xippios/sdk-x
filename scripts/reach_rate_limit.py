"""Use up X's limit of ``GET /2/usage/credits``, so that the request after it is refused with a 429.

Run from the clone or a worktree, the key in the environment through direnv, and where it ends
with the status 0 record the refusal right after it, within the window::

    direnv exec . uv run scripts/reach_rate_limit.py
    direnv exec . uv run scripts/record_fixture.py get_usage_credits rate_limited

X's pricing page states no price for the operation, and X reported a limit of 30 requests in 15
minutes on it (``docs/upstream/OBSERVED.md``, "The credit balance has a limit that the page does not
list"), where ``GET /2/usage/tweets``, the other read without a price, has 50. So the script sends
``MOST`` requests at most, and the recorder's is the next one.

Each request goes once, through the package's client at its pace of one a second, by core's
``send_once``, which retries nothing. The first 429 ends the run with the status 0, as ``MOST``
answers without one do, and the recorder's request then falls into the same window. Any other
refusal and a failure in transit end it with the status 1.

For each request the script prints its number, the HTTP status, or the class of the error where
no answer came, and the headers ``x-rate-limit-*`` and ``retry-after``. It prints nothing of the
answer's body, which is the paying account's money (https://github.com/xippios/sdk-x/issues/26).

``live.yml`` reads the balance every night at 01:24 UTC under the same limit, so a run starts at
least 15 minutes before it or after it.
"""

import os
import sys

import httpx
from xippios.core import XippiosError
from xippios.core.testing import send_once

from xippios.x._client import API_KEY_ENV, client

PATH = "/usage/credits"
MOST = 30
"""The most requests of a run, the limit that X reported on the operation."""


def seen(response: httpx.Response) -> str:
    """The status and the headers of the limit, never the body."""
    limits = [
        f"{name}: {value}"
        for name, value in sorted(response.headers.items())
        if name.startswith("x-rate-limit-") or name == "retry-after"
    ]
    return ", ".join([f"HTTP {response.status_code}", *limits])


def main() -> int:
    """Send until X's 429, ``MOST`` requests at most; the exit status."""
    print(  # noqa: T201
        f"estimate: no price; docs/upstream/pages/pricing.md states none for GET /2{PATH}; "
        f"{MOST} requests at most"
    )
    if not os.environ.get(API_KEY_ENV):
        print(f"nothing sent: {API_KEY_ENV} is not set")  # noqa: T201
        return 1
    for number in range(1, MOST + 1):
        try:
            response = send_once(client, PATH)
        except (XippiosError, ValueError) as failed:  # no answer, or a 3xx
            print(f"{number}: {type(failed).__name__}")  # noqa: T201
            print(f"stopped, and no 429 to record; requests sent: {number}")  # noqa: T201
            return 1
        print(f"{number}: {seen(response)}")  # noqa: T201
        if response.status_code == 429:
            print(f"the limit is reached; requests sent: {number}")  # noqa: T201
            return 0
        if response.status_code != 200:
            print(f"stopped, and no 429 to record; requests sent: {number}")  # noqa: T201
            return 1
    print(f"no 429 yet, the next request may bring it; requests sent: {MOST}")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
