# sdk-x — instructions for Claude Code

`xippios-x` wraps X API v2 as a typed Python client, an MCP server
and FastAPI routes, built on `xippios-core`. This file holds what an agent needs to work on
the package: what it wraps, its layout, its commands and what only it knows. The documents it
follows, sdk-core's conventions among them, are listed under
[`## Documents` in the README](README.md#documents); read them before you change a file. The
rules that no change breaks stand in `.claude/rules/never.md`, which Claude Code loads with
this file.

## What this package wraps

| | |
| --- | --- |
| Upstream | X API v2, https://x.com |
| API base URL | `https://api.x.com/2`: the one server that the OpenAPI document names, with the `/2` that each of its paths starts with (`docs/upstream/openapi/openapi.json`) |
| Documentation | https://docs.x.com/x-api/introduction, snapshotted in `docs/upstream/`; X API v2's OpenAPI document is kept beside it, its URL in `SPEC_URL` of `scripts/refresh_upstream.py` (`/refresh-upstream`) |
| Credentials | `X_API_KEY` from the environment, sent as `Authorization: Bearer`: the app's Bearer Token, which X calls the App only Access Token (`docs/upstream/pages/application-only.md`), not the console's "API Key", the OAuth 1.0a consumer key |
| Rate limit | 60 requests per minute, burst 1: a self-imposed pace, since X documents no per-minute limit for the operations wrapped (sdk-core ADR-0033, decision 1); enforced client-side in `_client.py`. X's own limits are a window of 15 minutes for each of these operations and app, one request a second besides for the archive search, which this pace keeps, and limits of 24 hours and of one second on others (`docs/upstream/pages/rate-limits.md`). The windows are spent and never rationed ahead: a spent one is answered at its 429, by `classify` in `_client.py` alone, with the wait until it resets. No `QuotaPolicy`, since one policy for a client cannot track the limits of each endpoint (sdk-core ADR-0033, decision 2; https://github.com/xippios/sdk-x/pull/3) |
| Write tools | no, this package is read-only |

The snapshot listed in `docs/upstream/FETCHED.md` is the reference for names, parameters and
semantics; a wrapper is never written from memory of the API. What X does but never documents
stands in `docs/upstream/OBSERVED.md`, each note with its request and its date, and the
docstring where the code reads it cites the note. An enumeration cites its note in the comment
beside its member, as that of `ReferencedPostType.REPOSTED` does, since its docstring reaches a
tool's schema and `tests/test_api.py` refuses a note there (sdk-core conventions §8; sdk-core
ADR-0031, decision 6; https://github.com/xippios/sdk-x/issues/103).

Release 0.4.0 ships under three records of this repository and sdk-core's conventions 1.31:
ADR-0001, X as a metered, content-bearing source (`docs/adr/0001-x-metered-content-source.md`);
ADR-0002, where the problems of an HTTP 200 page become an error
(`docs/adr/0002-where-the-problems-of-an-http-200-page-become-an-error.md`); and ADR-0003, the
cap of the post tools' answers (`docs/adr/0003-the-cap-of-the-post-tools-answers.md`).

## Layout

What this package adds to the family's tree, and its import path, stand in `docs/layout.md`,
imported here:

@docs/layout.md

## Commands

```bash
uv sync --all-extras
uv run pytest                      # offline, replays the fixtures
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pre-commit run --all-files
python3 -I scripts/adr_index.py --check   # the index matches the records in docs/adr/
uv run pytest -m live --tb=short --assert=plain   # needs XIPPIOS_LIVE_TESTS=1, X_API_KEY

uv run xippios-x-mcp   # stdio; add --http for streamable HTTP
```

`.github/workflows/live.yml` runs the live tests nightly at 01:24 UTC, a time derived from
the slug so that sources sharing a key never start together, and on demand; a pull request never runs them.
Only its `uv run pytest -m live --tb=short --assert=plain` step sees the key, from the org secret `X_API_KEY`.
Every live run takes `--tb=short --assert=plain`, since the log of `live.yml` is public:
the first keeps a failing test's frame arguments out of it, a raw upstream payload among
them, and the second the values a failed `assert` compares. A live test asserts on shapes
and counts, never on a raw payload.

## Template updates

This repository is generated from sdk-template, at the tag `.copier-answers.yml` records. A
template release reaches it in a pull request of its own, with
`uvx --from 'copier>=9.19' copier update --defaults --vcs-ref=<tag>` (conventions §15). The
update never overwrites a file this package fills, those that `_skip_if_exists` lists in
sdk-template's [`copier.yml`](https://github.com/xippios/sdk-template/blob/main/copier.yml),
and sdk-template's
[CHANGELOG](https://github.com/xippios/sdk-template/blob/main/CHANGELOG.md) says, per
release, what to port into those by hand in the same pull request.

The update writes every other file it renders again, since they are the template's,
`.claude/rules/never.md` among them. This package keeps no text of its own in them, the
docstring of `mcp.py` included: its own words go into a file it fills. A line it has to
add to one, such as a dependency in `pyproject.toml`, the update carries into the new
render, silently where the release leaves the lines around it alone and as a conflict
where it changes them.

## X API v2 specifics

X bills each read, and what it returns is other people's content. ADR-0001 settles both, and
the sections below say what the code does with them.

### The client

- **One host.** The package sends to `api.x.com` alone, through the one `client` of
  `_client.py`. The snapshot script reads docs.x.com too, without the key.
- **One attempt.** `RetryPolicy(max_attempts=1)`: X bills a read, and a second attempt after
  an answer that was lost on its way could be billed again (sdk-core ADR-0061, decision 10).
  So a 429, a 5xx and a network error reach the caller at once, the 429 with the seconds
  until the spent limit resets in `retry_after`, be it one of 15 minutes or of 24 hours, by
  X's own header `retry-after` where it sends one.
- **No cache.** The client keeps no response cache, since a page of X is billed and its age
  matters (sdk-core ADR-0061, decision 11).
- **The cursors are data.** `next_token` and `pagination_token` are declared with core's
  `register_data_name`, since core's credential rule takes the word `token` for a credential
  and would write them `REDACTED` in `meta.request` and in a recorded URL.

### Spend

X bills the users, posts and Lists of a successful answer and a count by its request, and no
failed request (`docs/upstream/pages/usage-and-billing.md`). The prices are those of
`docs/upstream/pages/pricing.md` in the snapshot that `docs/upstream/FETCHED.md` dates. The code
holds each once, in `src/xippios/x/_prices.py`, and each task's docstring gives its own, with how
the package counts what that page leaves open: a List's posts and members as posts and users,
the upper bound. A docstring cannot import a figure, so `tests/test_prices.py` holds that module
to the page, and to the module each price that the README and the docstrings of the tasks, the
wrappers and the live tests state. The page states no price for the usage and the credit balance
(`UNPRICED`, in the same module). There are two hard stops. The spending limit of a billing cycle
in X's Developer Console blocks every request once it is reached, until the next cycle (ADR-0001,
decision 2), and an empty credit balance stops the service until credits are added
(`docs/upstream/pages/pricing.md`, "Credit balance"); `get_usage_credits` reads the credits
left, `total_balance`, and not the room under the limit. A recording and a live run spend
credits too, so a script that spends prints its estimate before its first request.

### Fixtures and X content

Fixtures are recorded from @XDevelopers, @USDA and @FAO alone, and the recorder rewrites every
`text` and `description`, the `name`, `username` and `location` of every other user, the `name`
of every List and the strings of a long post's entities before the write; ids, times and counts
stay as sent (ADR-0001, decision 3; sdk-core ADR-0066, decision 1). The credit balance is the
paying account's money, so the recorder writes invented figures in its place that keep the
document's sums (https://github.com/xippios/sdk-x/issues/26). Three fixtures hold other
accounts' objects by nature, the members and the posts of a List that @XDevelopers owns and the
replies of a conversation that @USDA started, under the same rewrite.

The terms behind it are those of the X Developer Agreement
(`docs/upstream/terms/developer-agreement.md`). Posts, their ids and profile information are
"X Content" (I.12), the documentation is "X API" (I.10), and both are "Licensed Material"
(I.4), which III.A (d) forbids to distribute or to give any third party access to, "except as
expressly permitted in this Agreement". The X Developer Policy's "Content redistribution"
permits Post, Direct Message and User IDs, and public objects only by hand and within its
limits (`docs/upstream/terms/developer-policy.md`).

So the snapshot under `docs/upstream/` is Licensed Material too. It is kept under sdk-core
ADR-0028, decision 4, as https://github.com/xippios/sdk-x/pull/2 decided: reproduced for
reference with its attribution and URLs in `FETCHED.md`. Should X object, a pull request
replaces it with a summary that keeps the names and semantics the wrappers rely on.

### Recording fixtures

`/record-fixture` records with this source's own script, from the clone or a worktree, with
the key in the environment through direnv:
`direnv exec . uv run scripts/record_fixture.py <wrapper> <case> key=value ...`. It sends one
request through the package's client with core's `record`, which scrubs the exchange, runs
the script's `step` on it and writes `tests/fixtures/<wrapper>/<case>.json` once, never over
an existing file (sdk-core ADR-0066). It serves the fifteen wrappers, each with the path of its
operation (`WRAPPERS`), and reads the parameters that a wrapper takes from its signature
(`taken`). Its docstring holds these rules in full:

- **The guard.** A request that names another account than the three, its usernames, ids or
  query, is refused before it is sent. Users by id, a user's posts and a user's Lists name one
  of the three's ids, posts by id a post of theirs that a fixture of `get_users_by_usernames` or
  `get_users_posts` gives, a search is `from:<one of the three>`, alone or with `-is:retweet` and
  `-is:reply`, or the conversation of such a post, and a List is one of `LISTS`. `--unknown`
  admits one other username, user id or List id for an error case. Its answer is not written
  where a lookup of users returns a user who is not one of the three, nor where an id in the path
  is answered with any `data`, be it posts, Lists, the List or its members (`unknown_answered`).
  An answer without `data` is written, also for an id that X has.
- **The fields.** Each value of `expansions` and of a parameter that ends in `.fields` is refused
  before the request unless `ADMITTED` names it, so a list of fields that a wrapper gains takes
  no value until it stands there. An expansion or a field that could bring another account's
  object, or a value that the rewrite does not cover, stays outside. A field that a task is to
  ask for is admitted there first, with its rewrite where it holds free text: the tasks'
  `post.fields`, `author_id`, `in_reply_to_user_id` and `referenced_posts` among them, ids alone,
  and `note_post`, whose entities the rewrite covers; every `list.fields` value; every
  `usage.fields` value, numbers and ids of the project and its apps; and under `tweet.fields` the
  same post fields in the guides' names, for a recording where X refuses them in `post.fields`.
  The user, post and List fields are written out there and not imported from the tasks' sets,
  since the list guards what the rewrite covers (ADR-0001, decision 3). A List's members are
  other accounts, so `url` is refused for them (`NOT_ADMITTED_FOR`).
- **The rewrite.** `step` writes a placeholder for each value that it rewrites, for the balance an
  invented figure, and returns each value that it replaced but a handle of one of the three, which
  stands as sent elsewhere in the exchange. Core refuses the write where a returned value is left
  anywhere in the fixture. The unrewritten body is never written, and an answer with nothing to
  rewrite stays byte for byte. Before the rewrite it prints the length of each `text`, a
  `note_post`'s among them, and never a text (https://github.com/xippios/sdk-x/issues/24).
- **The spend.** The script prints its estimate before the request, an upper bound at the prices
  of `src/xippios/x/_prices.py`: a page sent without `max_results` counts at the document's
  default, and a user's posts, for which it states none, at its maximum, 100
  (https://github.com/xippios/sdk-x/issues/72). The usage and the credit balance count nothing
  (`UNPRICED`). `--wrong-key` sends an invalid key, for the 401, which bills nothing.
- **A spent limit.** A case named `rate_limited` is written from an HTTP 429 alone
  (`STATUS_OF_CASE`): an answer of another status is refused after the request, with nothing
  written. `scripts/reach_rate_limit.py` uses up the limit of `GET /2/usage/credits` before such a
  recording, with 30 requests at most (`MOST`), for which the pricing page states no price
  (https://github.com/xippios/sdk-x/issues/80). Start it at least 15 minutes before or after 01:24
  UTC, when `live.yml` reads the balance under the same limit, as its own docstring says.

The fixtures that were recorded before core's recorder dropped the headers that only identify
a request carry X's, `x-transaction-id`, which detect-secrets reads as a secret: hence the
audited entries of `.secrets.baseline`, but for the one of an example in the OpenAPI document.
A new fixture carries none and needs no entry for it, and a fixture recorded again takes its
entries out of the baseline.

### The task layer

Fourteen tasks in `tasks.py`, in the order of `__all__`, each one call of one wrapper that returns
X's page as sent in `Result.data`, the wrapper's response model: nothing is ranked, stored,
projected or collected across pages. The nouns are the OpenAPI document's, posts, users and
Lists, never "tweet" or "account" (ADR-0001, decision 4).

| Task | Wrapper | What X bills |
| --- | --- | --- |
| `get_users(usernames, *, expansions=None)` | `get_users_by_usernames` | each user found, up to 100, and with `expansions` each user's most recent post |
| `get_users_by_ids(ids, *, expansions=None)` | `get_users_by_ids` | likewise |
| `get_user_posts(id, *, max_results=10, pagination_token=None, start_time=None, end_time=None, since_id=None, until_id=None, exclude=None)` | `get_users_posts` | each post returned, 5 to 100 a page |
| `get_posts(ids)` | `get_posts_by_ids` | each post found, up to 100 |
| `search_recent_posts(query, *, max_results=10, next_token=None, start_time=None, end_time=None, since_id=None, until_id=None, sort_order=None)` | `search_posts_recent` | each post returned, 10 to 100 a page |
| `search_all_posts(query, *, max_results=10, next_token=None, start_time=None, end_time=None, since_id=None, until_id=None, sort_order=None)` | `search_posts_all` | each post returned, 10 to 100 a page |
| `count_posts(query, *, granularity="hour", next_token=None, start_time=None, end_time=None, since_id=None, until_id=None)` | `get_posts_counts_all` | the request, for one page of up to 31 days |
| `count_recent_posts(query, *, granularity="hour", next_token=None, start_time=None, end_time=None, since_id=None, until_id=None)` | `get_posts_counts_recent` | the request, over the last seven days |
| `get_user_owned_lists(id, *, max_results=10, pagination_token=None)` | `get_users_owned_lists` | each List returned, 1 to 100 a page |
| `get_list(id)` | `get_lists_by_id` | the List found |
| `get_list_posts(id, *, max_results=10, pagination_token=None)` | `get_lists_posts` | each post returned, 1 to 100 a page |
| `get_list_members(id, *, max_results=10, pagination_token=None)` | `get_lists_members` | each member returned, 1 to 100 a page, counted as a user |
| `get_usage(*, days=7)` | `get_usage` | nothing that the pricing page states |
| `get_usage_credits()` | `get_usage_credits` | nothing that the pricing page states |

The wrapper `get_users_followed_lists` has no task: X answered its recorded request with HTTP
403, `client-not-enrolled`, at the app's level of access (README, `## Scope`;
https://github.com/xippios/sdk-x/issues/92). The docstring of `tasks.py` holds what the tasks
share, the spend, the fields, the paging, the `meta` and the answers without data, and that of
`MCP_CAPS` the arithmetic of the caps. The choices behind them:

- **Arguments.** What identifies the answer is positional, and every other argument is
  keyword-only, the paging token before the times (sdk-core ADR-0061, decision 5), and the ids,
  the posts left out and the order after them, under X's names
  (https://github.com/xippios/sdk-x/issues/25). A default is X's own where the document states
  one, but for a page of a List's posts, of its members and of a user's Lists, 10 where X's is
  100, since X bills each item (ADR-0001, the amendment of 2026-12-02). A user's posts, for which
  the document states no default, take the same 10 (sdk-core ADR-0060, decision 8, amendment
  2026-12-02). The largest page is X's own too, but for the archive search, 100 posts where X
  takes 500 (`ARCHIVE_SEARCH_PAGE_LIMIT`; ADR-0001, decision 4;
  https://github.com/xippios/sdk-x/issues/117). A list argument makes a task's HTTP route a `POST`
  with a JSON body, so a list added to a task that had none moves its route (sdk-core ADR-0007).
- **Fields.** They are fixed: `USER_FIELDS`, `MEMBER_FIELDS`, `USER_FIELDS` without `url`,
  `POST_FIELDS` and every `list.fields` and `usage.fields` value. `POST_FIELDS` gives each post
  its `author_id`, the `in_reply_to_user_id` of a reply, its `referenced_posts` by id and a long
  post's whole text in `note_post` (https://github.com/xippios/sdk-x/issues/24). `expansions`
  of `get_users` and `get_users_by_ids` takes `most_recent_post_id` alone, which no other task
  takes (https://github.com/xippios/sdk-x/issues/62).
- **A conversation** has no task: it is the caller's
  `search_recent_posts("conversation_id:<id>")` (ADR-0001, the amendment of 2026-12-02), and for
  one older than seven days the same query of `search_all_posts` with a `start_time` before its
  first post, since `docs/upstream/` does not say how far back X searches without one.
- **Searches.** Two tasks search, `search_recent_posts` over the last seven days and
  `search_all_posts` by X's full-archive search (https://github.com/xippios/sdk-x/issues/39). No
  recording of the second holds a post older than seven days.
- **Counts.** Two tasks count, `count_posts` over the full archive
  (https://github.com/xippios/sdk-x/pull/8) and `count_recent_posts` over the last seven days
  (https://github.com/xippios/sdk-x/issues/22).
- **Queries.** A query goes to X as given. One that is longer than X's guides allow a
  pay-per-usage app is refused before the call (`SEARCH_QUERY_LIMIT`,
  `ARCHIVE_SEARCH_QUERY_LIMIT`, `COUNTS_QUERY_LIMIT`, `RECENT_COUNTS_QUERY_LIMIT`), while the
  wrappers keep the OpenAPI document's own bound, Enterprise's.
- **Refusals.** Beside the bounds of each argument, a call is refused before its request only
  where the document says so: `since_id` beside `start_time` and `until_id` beside `end_time`
  in both searches, and a `since_id` not below `until_id` in a user's posts
  (https://github.com/xippios/sdk-x/issues/25).
- **Absence.** `get_users`, `get_users_by_ids` and `get_posts` ask for a list and return X's
  page however many X finds, none included, with a problem in `errors` for each that it does
  not. `get_user_posts`, `get_user_owned_lists`, `get_list`, `get_list_posts` and
  `get_list_members` name one user or one List and raise `NotFoundError` with X's words where X
  has none, a page without `data` whose every problem is `resource-not-found` (ADR-0002,
  decision 2 with its amendments; https://github.com/xippios/sdk-x/issues/63). A search without a
  match is an empty page.
- **Withheld posts.** `get_user_posts` and `get_list_posts` raise `AuthError` with X's words for
  a page without `data` whose every problem is `not-authorized-for-resource`, X's documented
  answer for a protected user's posts or a private List's (conventions §5; ADR-0002, decision 3;
  https://github.com/xippios/sdk-x/issues/32). The other tasks return such a page as sent,
  `get_list` and `get_list_members` among them (ADR-0002, decision 4). No recording holds one, so
  the tests build it in the shape of the recorded answer for an unknown id.
- **`meta`.** `retrieved_at` is the time of the wrapper's `Answer`. `published_at`, `vintage`
  and `total` are `None`: X states no release time, no release identifier and no count of all
  matches (sdk-core ADR-0041, decision 1; sdk-core ADR-0034).
- **MCP caps.** A tool's result is one page, which `MCP_CAPS` lets return whole with its
  `next_token` for text in Latin script, a page of 100 posts among them (ADR-0003); a long post's
  `note_post` can pass the bound, and the page is cut with the note. `get_list`, `get_usage` and
  `get_usage_credits` have no entry and keep the family's default. A change of `USER_FIELDS`,
  `POST_FIELDS` or `LIST_FIELDS` measures it again on the fixtures. No tool pages its cut
  answer, since a second run of its task would be billed again (sdk-core ADR-0038, decision 4;
  sdk-core ADR-0061, decision 9).

### Live tests

`tests/test_live.py` has one smoke test for each task, one request each, and each fails on an
empty page: the recent search reads @USDA, @FAO and @XDevelopers together, the archive search
@USDA's posts of November 2026, which the recent one no longer reaches, and the tests of a user's
posts, a List's posts, its members and a user's Lists expect one item at least. A run on
`workflow_dispatch` or a local one sends all fourteen. The nightly run (`GITHUB_EVENT_NAME`
`schedule`) spends one billable call, at most one a night as ADR-0001's decision 2 has it: the
test of the task whose turn it is by the day's ordinal number (`tonight`), so that each of the
twelve that X bills runs once in twelve nights. It reads the usage and the credit balance besides
(`UNPRICED`), and the eleven other tests skip there, through the fixture `nightly_turn`
(ADR-0001, decision 2, amendment of 2026-12-04; https://github.com/xippios/sdk-x/issues/30). A
new task joins the turn by its test, named `test_<task>`, and `tests/test_tasks.py` holds the
rule.

### Paths, names and errors

- **Paths.** `BASE_URL` already holds the `/2` of the document's paths, so a wrapper calls
  `/tweets`, never `/2/tweets`.
- **Names.** The OpenAPI document writes `post` where X's guides write `tweet`
  (`post.fields`, `referenced_posts`, `note_post`, `most_recent_post_id`), and the document's
  names are the ones that a wrapper sends and a model carries. A wrapper's argument is such a
  name in Python's spelling, `post_fields` for `post.fields`. A model accepts the guides'
  spelling too, by `validation_alias`, so a page reads the same whichever X sent, and
  `dump_upstream` writes the document's names (`models.py`). X takes `author_id`,
  `in_reply_to_user_id` and `referenced_posts` in `post.fields`, though the document lists
  them as expansions alone (`docs/upstream/OBSERVED.md`, "The author, the reply and the
  reference are taken in post.fields").
- **Value sets.** The enumerations of `models.py` are written by hand from the document, and
  `tests/test_api.py` reads each against it (sdk-core ADR-0061, decision 12).
- **Errors.** `classify` maps X's problems and its `{"errors": [...]}` bodies, once, and its
  docstring holds the mapping (conventions §5). A usage cap is a `RateLimitError` whose
  `retry_after` is the longest billing cycle, 31 days, since X's answer does not say when the
  cycle ends; its text names `get_usage`, over MCP `x_get_usage`, which gives the day,
  `cap_reset_day` (https://github.com/xippios/sdk-x/issues/44).
- **A 200 is never an error.** X puts a username or an id that it does not find into `errors`
  of an HTTP 200 ("Partial errors", `docs/upstream/pages/response-codes-and-errors.md`). The
  wrapper returns the page as sent (sdk-core ADR-0028), and the task decides on absence and on
  withheld posts (The task layer above).
