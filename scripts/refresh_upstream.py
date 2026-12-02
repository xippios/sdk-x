"""Refresh the upstream documentation snapshot in ``docs/upstream/`` (``/refresh-upstream``).

The script declares the snapshot, ``SNAPSHOT``, and core's frame runs it
(``xippios.core.refresh``, sdk-core ADR-0062): the fetch, the attribution check,
``FETCHED.md``, the write and ``--check`` are the frame's. X documents API v2 on docs.x.com,
which serves every page as Markdown when ``.md`` is appended to its URL, and in an OpenAPI
document, ``SPEC_URL``, which the API serves itself. Every page is public and named at the
address that answers it, so the snapshot hands the frame no client, the frame's own holds no
credentials, and a capture sends one request a page. What is X's own are its pages, its
attribution and two hooks:

- ``pages/*.md``: the pages on pricing, usage and billing, the usage endpoint, rate limits,
  response codes and errors, fields, pagination, post counts, the search operators (the
  query syntax of recent search and of the post counts), and OAuth 2.0 with app-only
  Bearer Token authentication; ``terms/developer-agreement.md`` and
  ``terms/developer-policy.md``, the X Developer Agreement and the X Developer Policy, the
  terms that bind the X API and X Content. Each is the Markdown form, byte for byte, and
  holds the title that ``_markdown`` names, so a moved or replaced page stops the run;
- ``DOCS_URL``, the HTML page, read without a file for what the Markdown form leaves out: its
  site footer links X's Terms of Service and states no copyright line;
- ``openapi/openapi.json``: the OpenAPI document of X API v2, byte for byte, which ``reduce``
  holds to its title. X serves the OAuth 2.0 scope lists of its ``security`` requirements in
  a new order on each request, so ``canonical`` gives ``--check`` the document with those
  lists sorted.

Run from the repository root::

    uv run scripts/refresh_upstream.py            # fetch, then write the snapshot
    uv run scripts/refresh_upstream.py --check    # fetch and compare; write nothing
"""

import json
from pathlib import Path
from typing import Any

from xippios.core.refresh import (
    NotFetched,
    Page,
    Response,
    Snapshot,
    Statement,
    changed,
    parse_json,
    run,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = "https://docs.x.com"
DOCS_URL = f"{DOCS}/x-api/introduction"
"""Where the documentation lives: ``upstream_docs_url`` in ``.copier-answers.yml``."""
SPEC_URL = "https://api.x.com/2/openapi.json"
"""The machine-readable API document: X API v2's OpenAPI document, which the API serves.

docs.x.com's llms.txt index names an OpenAPI specification as the API's machine-readable
contract; the API serves the document itself at this URL.
"""
SPEC_TITLE = "X API v2"
"""``info.title`` of the document; another stops the run."""
LICENCE_URL = "https://developer.x.com/en/developer-terms/agreement-and-policy.html"
"""The address that the document gives its licence and its terms of service."""
TERMS_URL = "https://x.com/en/tos"
"""X's Terms of Service, which the site footer of the documentation links."""


def _markdown(path: str, file: str, title: str, *, terms: bool = False) -> Page:
    """A docs.x.com page in its Markdown form, its URL with ``.md`` appended.

    ``title`` is its ``# `` heading as printed, a line of its own that the page must hold.
    """
    return Page(
        f"{DOCS}/{path}.md",
        file,
        note="the page's Markdown form, verbatim",
        names=f"\n# {title}\n",
        terms=terms,
    )


AGREEMENT = _markdown(
    "developer-terms/agreement",
    "terms/developer-agreement.md",
    "X Developer Agreement",
    terms=True,
)
POLICY = _markdown(
    "developer-terms/policy", "terms/developer-policy.md", "X Developer Policy", terms=True
)

PAGES: tuple[Page, ...] = (
    _markdown(
        "x-api/getting-started/pricing",
        "pages/pricing.md",
        "X API pay-per-usage pricing and credits",
    ),
    _markdown("x-api/fundamentals/post-cap", "pages/usage-and-billing.md", "Usage and Billing"),
    _markdown("x-api/usage/introduction", "pages/usage.md", "Usage"),
    _markdown("x-api/fundamentals/rate-limits", "pages/rate-limits.md", "X API Rate Limits"),
    _markdown(
        "x-api/fundamentals/response-codes-and-errors",
        "pages/response-codes-and-errors.md",
        "Response Codes & Errors",
    ),
    _markdown("x-api/fundamentals/fields", "pages/fields.md", "Fields"),
    _markdown("x-api/fundamentals/pagination", "pages/pagination.md", "Pagination"),
    _markdown("x-api/posts/counts/introduction", "pages/post-counts.md", "Post Counts"),
    _markdown(
        "x-api/posts/search/integrate/operators", "pages/search-operators.md", "Search Operators"
    ),
    _markdown("fundamentals/authentication/oauth-2-0/overview", "pages/oauth-2-0.md", "OAuth 2.0"),
    _markdown(
        "fundamentals/authentication/oauth-2-0/application-only",
        "pages/application-only.md",
        "App only authentication and OAuth 2.0 Bearer Token",
    ),
    AGREEMENT,
    POLICY,
    Page(
        DOCS_URL,
        note="the HTML page, read for the statements that its Markdown form leaves out, its "
        "site footer's (Attribution); its HTML changes with every build of the site",
        stable=False,
    ),
    Page(
        SPEC_URL,
        "openapi/openapi.json",
        note="verbatim; the scope lists of its security requirements come in a new order on "
        "each request (How this is captured)",
    ),
)
"""Every page the snapshot records, in the order of ``FETCHED.md``'s rows."""

ATTRIBUTION: tuple[Statement, ...] = (
    Statement(
        "X Developer Agreement",
        AGREEMENT.url,
        "the title of the binding agreement that governs access to and use of the X API and X "
        "Content, kept whole",
    ),
    Statement(
        "Last Updated: April 27, 2026",
        AGREEMENT.url,
        "the date under the X Developer Agreement's title",
    ),
    Statement(
        "X Developer Policy",
        POLICY.url,
        "the title of the policy that is part of the contract that governs the X API and X "
        "Content, as its first section says, kept whole",
    ),
    Statement(
        "X Developer Agreement and Policy",
        SPEC_URL,
        "the name of the OpenAPI document's `info.license`, whose url `info.termsOfService` "
        "gives as well; `OBSERVED.md` says where it leads",
        LICENCE_URL,
    ),
    Statement(
        "X Developers",
        SPEC_URL,
        "the name of the OpenAPI document's `info.contact`, whom to ask",
        "https://developer.x.com/",
    ),
    Statement(
        "Terms of Service",
        DOCS_URL,
        "a link in the site footer of the docs.x.com pages, under Legal, beside Privacy "
        "Policy, Cookies and Developer Terms; the footer prints no copyright line",
        TERMS_URL,
    ),
)
"""Every copyright line, licence or terms of use the documentation states, as printed."""

NOT_FETCHED: tuple[NotFetched, ...] = (
    NotFetched(
        TERMS_URL,
        "X's Terms of Service, which the site footer links: the terms of the service for its "
        "users, no API documentation; cited under Attribution",
    ),
    NotFetched(
        LICENCE_URL,
        "the address that the OpenAPI document gives its licence and its terms: it leads to a "
        "missing page (`OBSERVED.md`), and the two documents that it names are kept under "
        "`terms/`",
    ),
    NotFetched(
        f"{DOCS}/llms.txt",
        "the index for agents that each page names at its top: the list of every page of the "
        "documentation, no API documentation itself",
    ),
    NotFetched(
        f"{DOCS}/developer-terms/restricted-use-cases",
        "the API Restricted Use Rules, which the X Developer Agreement incorporates: rules on the "
        "uses of X Content, no API documentation",
    ),
)
"""The pages beside the API's own that the documentation links and the snapshot deliberately does
not request. How far a kept page's other links take a row is open
(https://github.com/xippios/sdk-core/issues/638)."""

VOCABULARY = ('"copyright"', "withheld due to a copyright claim")
"""Words of the API that the statement search would read as statements, which ``CAPTURE``
explains."""

CAPTURE = f"""\
docs.x.com serves each page as Markdown when `.md` is appended to its URL, the form its index
for agents, {DOCS}/llms.txt, points to; the script fetches that form and keeps it verbatim,
the notice of the documentation index at its top included. Nothing is converted, so every
table is the page's own pipe table and none is kept as HTML. The Markdown form carries no site
chrome, so the HTML page at {DOCS_URL} is read for what its footer states, and its text is not
kept.

The OpenAPI document is the one the API serves at {SPEC_URL}, kept byte for byte as fetched;
its `info` names the X Developer Agreement and Policy as its licence and terms, the two
documents kept whole under `terms/`. X serves the OAuth 2.0 scope lists of the document's
`security` requirements in a new order on each request (`OBSERVED.md`). A write run writes the
body as fetched, in that request's order, so a refresh's diff shows reordered scope lists.
`--check` compares the document as text with those lists sorted and nothing else changed: where
the file or the fetched body is not exactly the document written with
`json.dumps(indent=2, ensure_ascii=False)`, as X serves it, it compares their bytes, so a
difference in key order, whitespace, escapes or numbers still counts.

Two wordings of the OpenAPI document state no copyright, and the check reads past them: a
`withheld` object has a boolean field `copyright`, described as "Indicates whether this content
is withheld due to a copyright claim."

docs.x.com sends no ETag, and a Last-Modified that moves while a page stands (`OBSERVED.md`),
which `--check` names and counts as no difference. The API sends neither validator for the
OpenAPI document.
"""
"""``FETCHED.md``'s "How this is captured": what is converted, cut or left out, and why."""


def reduce(page: Page, response: Response) -> bytes:
    """The content ``page``'s file is written with: the body as fetched, byte for byte.

    A document at ``SPEC_URL`` that is not X API v2's OpenAPI 3 document stops the run.
    """
    if page.url == SPEC_URL:
        document = parse_json(response)
        info = document.get("info") if isinstance(document, dict) else None
        if not isinstance(info, dict) or not str(document.get("openapi")).startswith("3."):
            raise changed(page.url, "it is not an OpenAPI 3 document")
        if info.get("title") != SPEC_TITLE:
            raise changed(page.url, f"its info.title is not {SPEC_TITLE!r}")
    return response.body


def _sort_scopes(node: Any) -> None:
    """Sort, in place, the scope lists of every ``security`` requirement under ``node``."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "security" and isinstance(value, list):
                for requirement in value:
                    if isinstance(requirement, dict):
                        for scheme, scopes in requirement.items():
                            if isinstance(scopes, list):
                                requirement[scheme] = sorted(scopes, key=json.dumps)
            else:
                _sort_scopes(value)
    elif isinstance(node, list):
        for item in node:
            _sort_scopes(item)


def canonical(page: Page, content: bytes) -> bytes:
    """The form ``--check`` compares a file in: its content, the OpenAPI document's scopes sorted.

    X serves the scope lists of the document's security requirements in a new order on each
    request. A document that is not exactly ``json.dumps(indent=2, ensure_ascii=False)`` of
    what it parses to, as X serves it, a key twice among the reasons, stays as it is: then its
    bytes compare, so nothing but the order of the scope lists is ever ignored.
    """
    if page.url != SPEC_URL:
        return content
    try:
        document = json.loads(content)
    except ValueError:
        return content
    if json.dumps(document, indent=2, ensure_ascii=False).encode("utf-8") != content:
        return content
    _sort_scopes(document)
    return json.dumps(document, indent=2, ensure_ascii=False).encode("utf-8")


SNAPSHOT = Snapshot(
    name="X API v2",
    slug="x",
    pages=PAGES,
    attribution=ATTRIBUTION,
    not_fetched=NOT_FETCHED,
    vocabulary=VOCABULARY,
    capture=CAPTURE,
    out=ROOT / "docs/upstream",
    reduce=reduce,
    canonical=canonical,
)

if __name__ == "__main__":
    raise SystemExit(run(SNAPSHOT))
