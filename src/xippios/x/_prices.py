"""What X bills a read in USD, the one place of each price in the package's code.

The figures are those of ``docs/upstream/pages/pricing.md`` in the snapshot that
``docs/upstream/FETCHED.md`` dates, each named after its row there. ``scripts/record_fixture.py``
computes its estimate from them, and ``tests/test_live.py`` leaves the tasks of ``UNPRICED`` out of
its nightly turn. A docstring and the README's status table cannot import a figure, so
``tests/test_prices.py`` holds each text that states one to this module, and this module to the page
(https://github.com/xippios/sdk-x/issues/45).
"""

POST = 0.005
"""Posts: Read, for each post returned."""
USER = 0.010
"""User: Read, for each user returned."""
LIST = 0.005
"""List: Read, for each List returned."""
COUNTS_ALL = 0.010
"""Counts: All, for each request of ``GET /2/tweets/counts/all``."""
COUNTS_RECENT = 0.005
"""Counts: Recent, for each request of ``GET /2/tweets/counts/recent``."""

UNPRICED = frozenset({"get_usage", "get_usage_credits"})
"""The operations that the page gives no price, ``GET /2/usage/tweets`` and
``GET /2/usage/credits``, by the name that the wrapper and the task of each share."""
