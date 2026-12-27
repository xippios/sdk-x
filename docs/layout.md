# Layout

The files that every source of the family holds are laid out once, in the tree of
sdk-template's README,
[What gets generated](https://github.com/xippios/sdk-template/blob/main/README.md#what-gets-generated).
This file holds what `xippios-x` adds to that tree, a module, a task file, a
script or a test of its own, each with what it holds, and the change that adds one updates it.

The import path is `xippios.x` (sdk-core ADR-0006); `src/xippios/` is a
namespace package.

```
src/xippios/x/
  _client.py       also the two cursors declared data, next_token and pagination_token, and the
                   waits that classify gives where X's answer states none, RATE_LIMIT_WINDOW and
                   BILLING_CYCLE; the client sends each request once and keeps no cache
  _prices.py       what X bills a read, POST, USER, LIST, COUNTS_ALL and COUNTS_RECENT, and the
                   operations that its pricing page gives no price, UNPRICED
  models.py        the OpenAPI document's User, Post, List, Expansions, Problem, Usage, the answers
                   of the fifteen operations and their parts, each field under the document's name
                   and read in the guides' spelling too; and fourteen enumerations written by hand
                   from the document, the values of the parameters and of four schemas
  api/             one module per operation, named after its operationId: get_users_by_usernames,
                   get_users_by_ids, get_posts_by_ids, get_users_posts, get_posts_counts_all,
                   search_posts_recent, search_posts_all, get_posts_counts_recent,
                   get_users_owned_lists, get_users_followed_lists, get_lists_by_id,
                   get_lists_posts, get_lists_members, get_usage and get_usage_credits;
                   _query, which turns an argument into the text that X takes and refuses one
                   outside the document's bounds, and holds the pattern of an id and that of a
                   username, ID and USERNAME
  tasks.py         also the fields that the tasks ask for, USER_FIELDS, MEMBER_FIELDS,
                   USER_EXPANSIONS, POST_FIELDS, USAGE_FIELDS and LIST_FIELDS, and the longest
                   queries that they send, SEARCH_QUERY_LIMIT, ARCHIVE_SEARCH_QUERY_LIMIT,
                   COUNTS_QUERY_LIMIT and RECENT_COUNTS_QUERY_LIMIT, and the largest page of the
                   archive search, ARCHIVE_SEARCH_PAGE_LIMIT
scripts/
  reach_rate_limit.py  uses up X's limit of the credit balance, thirty requests at most, so that
                   the recorder's next request is answered with a 429
  record_fixture.py  the recorder, on core's record: it refuses before the request what could
                   bring in another account's content, prints what the request may cost at the prices
                   of _prices.py, and rewrites X Content and invents the credit balance's figures
                   before the write; it takes the parameters of a wrapper from its signature, and
                   writes a case named rate_limited from a 429 alone
tests/
  fixtures/        recorded exchanges, <wrapper>/<case>.json, X Content rewritten, never
                   hand-written
  test_api.py      the fifteen wrappers over their recordings, the refusals of their arguments,
                   and the enumerations and the models of models.py and the patterns of an id and a
                   username against the OpenAPI document
  test_client.py   classify over the recorded refusals, and over answers that a test builds
                   where X's documentation states one that no recording holds; the pace and the one
                   attempt
  test_contract.py what the package declares to a host, ENV_VARS and build(), and the name of its
                   entry point
  test_observed.py  the notes of docs/upstream/OBSERVED.md: the day of each sample, the notes that
                   the code cites, and that no dated note of what X answered stands elsewhere
  test_prices.py   the prices of _prices.py against X's pricing page, and against them the figures
                   that the docstrings of the tasks, of the wrappers and of the live tests and the
                   README state
  test_reach_rate_limit.py  the script that reaches the limit: its ceiling, where it stops, and
                   that it prints nothing of the balance
  test_record_fixture.py  the recorder's guard, its estimate and its rewrite, the parameters that
                   it takes against those that each wrapper sends, and every recorded fixture through
                   the rewrite unchanged
  test_refresh_upstream.py  the snapshot script's declaration and hooks, offline, against the
                   committed files
docs/
  upstream/        also pages/, the guides of docs.x.com in Markdown; terms/, the X Developer
                   Agreement and the X Developer Policy; openapi/, X API v2's OpenAPI document; and
                   OBSERVED.md, written by hand, what X does but never documents
```
