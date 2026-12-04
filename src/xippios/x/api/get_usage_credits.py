"""``GET /2/usage/credits``, operation ``getUsageCredits``: the credit balance in US dollars.

Reference: ``docs/upstream/openapi/openapi.json``, ``paths./2/usage/credits.get``: no parameter;
the answer ``GetUsageCreditsResponse``: ``data`` (``GetUsageCreditsResponseData``:
``total_balance``, ``prepaid_balance``, ``free_balance``, ``free_grants``) and ``errors``. The
balance is that of the account that pays for the Bearer Token's app, "the payer's
developer-platform credit balance in USD", and ``total_balance`` is
``max(0, prepaid_balance + free_balance)``, as the document's description of the operation says.

Price: ``pages/pricing.md`` states none for this operation. Limit: ``pages/rate-limits.md``
states none.
"""

from xippios.core import Answer

from xippios.x._client import client
from xippios.x.models import GetUsageCreditsResponse

__all__ = ["get_usage_credits"]


async def get_usage_credits() -> Answer[GetUsageCreditsResponse]:
    """``getUsageCredits``: the credit balance left to the app's X account, in US dollars.

    Returns:
        The ``Answer``: in ``payload`` the balance in ``data`` and problems in ``errors``;
        in ``retrieved_at`` when it arrived.

    Raises:
        AuthError: X refused the key in ``X_API_KEY`` (HTTP 401).
        RateLimitError: A rate limit of X is spent, ``retry_after`` set.
    """
    return await client.get_answer(
        "/usage/credits", parse=GetUsageCreditsResponse, endpoint="getUsageCredits"
    )
