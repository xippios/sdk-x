# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/) (pre-1.0: breaking changes bump the minor).

## [0.5.0] - 2026-12-28

### Added

- `get_list` returns one List by its id, with its name, description, creation time and counts, and
  raises `NotFoundError` with X's words for a List that X does not have. It comes with the tool
  `x_get_list`, its HTTP route and the wrapper `get_lists_by_id`.
  (ADR-0002, https://github.com/xippios/sdk-x/issues/40)
- `search_all_posts` sends a query to X's full-archive search, where `search_recent_posts` covers
  the last seven days. It returns one page of 10 to 100 posts, takes a query of up to 1,024
  characters and comes with the tool `x_search_all_posts`, its HTTP route and the wrapper
  `search_posts_all`. Name `start_time` for posts older than seven days.
  (ADR-0003, https://github.com/xippios/sdk-x/issues/39)

### Changed

- The descriptions of `get_list` and `get_list_members`, which an agent reads as those of
  `x_get_list` and `x_get_list_members`, say what a List that X withholds returns: X's HTTP 200 as
  sent, without `data` and with X's problem in `errors`. The README says so too. No task changes
  what it sends or returns.
  (ADR-0002, https://github.com/xippios/sdk-x/issues/124)
- `CLAUDE.md` describes the package with its fourteen tasks and fifteen wrappers: the archive
  search and a List by its id, the five tasks that raise `NotFoundError` for a user or a List that
  X does not have, the one place of the prices, the recorder's rules and the nightly turn of
  twelve nights. No task changes what it sends or returns.
  (https://github.com/xippios/sdk-x/issues/115)
- The prices of X's reads, the tasks' field sets, the parameters that the recorder takes and the
  pattern of an id each stand once in the repository, and a test holds every price that a docstring
  or the README states to the one definition. No task changes what it sends or returns.
  (https://github.com/xippios/sdk-x/issues/45)
- The wait of a spent rate limit is tested on X's own 429. After 30 calls of `get_usage_credits` in
  15 minutes X refuses the next one, and `RateLimitError.retry_after` is X's `retry-after`, the
  seconds until the window resets. `scripts/reach_rate_limit.py` uses up that limit, 30 requests at
  most, and `scripts/record_fixture.py` writes a case named `rate_limited` from a 429 alone.
  (https://github.com/xippios/sdk-x/issues/80)

### Breaking

- `get_list_members` raises `NotFoundError` with X's words for a List that X does not have, as
  `get_list_posts` does, where it returned X's page with the problem in `errors`. Over MCP
  `x_get_list_members` answers with the error's text, and its HTTP route with a 404.
  (ADR-0002, https://github.com/xippios/sdk-x/issues/89)

## [0.4.0] - 2026-12-05

### Added

- The package exports `Exclude` and `SortOrder`, the values of `exclude` of `get_user_posts` and
  of `sort_order` of `search_recent_posts`, beside `Granularity`, so `from xippios.x import
  Exclude, SortOrder` gives a caller the typed values. (https://github.com/xippios/sdk-x/issues/99)
- `get_user_owned_lists(id, *, max_results, pagination_token)`, over MCP
  `x_get_user_owned_lists`, reads one page of the Lists that a user owns, each with every
  `list.fields` value, at 0.005 USD a List and 10 a page by default, where X's own default is 100.
  A user that X does not have raises `NotFoundError`, and the List ids are those that
  `get_list_posts` and `get_list_members` take. The wrappers `get_users_owned_lists` and
  `get_users_followed_lists` stand beside it, and the followed Lists have no task, since X
  answered their request with HTTP 403, `client-not-enrolled`. (ADR-0001,
  https://github.com/xippios/sdk-x/issues/27, https://github.com/xippios/sdk-x/issues/92)
- `get_usage_credits()`, over MCP `x_get_usage_credits`, reads the credit balance left to the
  key's X account in US dollars, its total, prepaid and free balances and each free grant, as
  `Decimal`. The server's instructions name it, so that an agent can read what is left before a
  call that X bills. (https://github.com/xippios/sdk-x/issues/26)
- `get_users_by_ids(ids, *, expansions)`, over MCP `x_get_users_by_ids`, reads up to 100 users by
  id with the fields and the one expansion that `get_users` takes, at 0.010 USD a user found. It
  reads the users behind the `author_id` of a post and the id of a List's member, and an id that X
  does not find is a problem in `errors` beside the users found.
  (https://github.com/xippios/sdk-x/issues/79)
- `get_user_posts`, `search_recent_posts`, `count_posts` and `count_recent_posts` take `since_id`
  and `until_id`, which bound a page or a count by post ids, `get_user_posts` also `exclude`,
  which leaves out `replies`, `retweets` or both, and `search_recent_posts` also `sort_order`. A
  `since_id` not below `until_id` of a user's posts, and an id beside its time in the search, are
  refused before the request, as X's OpenAPI document states. X's archive count since a post,
  without a start time, starts at that post and counts it.
  (https://github.com/xippios/sdk-x/issues/25)
- Each post that `get_user_posts`, `get_posts`, `search_recent_posts` and `get_list_posts`
  return, and the most recent post that `get_users` brings with `expansions`, carries its
  `author_id`, the `in_reply_to_user_id` of a reply, its `referenced_posts`, the type and id of
  each post that it reposts, quotes or replies to, and a long post's whole text in `note_post`.
  A repost's type is `reposted`, as X sends it, beside the document's `retweeted`. The MCP cap of
  the post tools is 140,000 bytes, so that a page of 100 posts still comes whole. (ADR-0003,
  https://github.com/xippios/sdk-x/issues/24, https://github.com/xippios/sdk-x/issues/95)
- `count_recent_posts(query, *, granularity, next_token, start_time, end_time)`, over MCP
  `x_count_recent_posts`, counts the posts of the last seven days by day, hour or minute, at
  0.005 USD a request, half the price of `count_posts`. It refuses a query of more than 512
  characters before the request, the length that X's pages give the recent counts.
  (https://github.com/xippios/sdk-x/issues/22)
- `get_list_members(id, *, max_results, pagination_token)`, over MCP `x_get_list_members`, reads
  one page of a List's members, counted at 0.010 USD a member as a user. The page holds 10 members
  by default, where X's own default is 100, since X bills each member returned, and a member comes
  without `url`, since a List's members are other accounts. A List that X does not have returns
  X's page as sent, with no `NotFoundError` as `get_list_posts` raises.
  (ADR-0001, https://github.com/xippios/sdk-x/issues/23)
- `get_posts(ids)`, over MCP `x_get_posts`, reads up to 100 posts by id with the fields that the
  other post tasks ask for, at 0.005 USD a post returned. An id that X does not find is a problem
  in `errors` beside the posts found. (https://github.com/xippios/sdk-x/issues/21)

### Changed

- Each live test fails on an empty page: the search reads @USDA, @FAO and @XDevelopers together,
  and the tests of a user's posts and of a List's posts expect at least one post. The nightly run
  sends the test of one task that X bills, in turn by the day's number, so that each of the ten
  runs once in ten nights, and the tests of the usage and the credit balance, three requests where
  it sent the lookup alone. (https://github.com/xippios/sdk-x/issues/30)
- `scripts/record_fixture.py` records users by id, the Lists that a user owns or follows and the
  credit balance, for the three accounts' ids alone, and counts a List at 0.005 USD. It rewrites
  every List's `name` beside its `description`, and writes the balance's figures and each grant's
  amount as invented figures that keep the document's sums. Its step hands core each figure that
  it replaced, so that core refuses a write that keeps one as X sent it.
  (https://github.com/xippios/sdk-x/issues/26, https://github.com/xippios/sdk-x/issues/27,
  https://github.com/xippios/sdk-x/issues/97)
- `scripts/record_fixture.py` takes `since_id` and `until_id` for a user's posts and both
  counts, and `exclude` for a user's posts, as the wrappers send them.
  (https://github.com/xippios/sdk-x/issues/25)
- `scripts/record_fixture.py` admits a post's `author_id`, `in_reply_to_user_id`,
  `referenced_posts` and `note_post` in `post.fields`, and the same values under the guides'
  `tweet.fields`, and rewrites every string of a long post's note entities, its tags, mentions
  and URLs, but an id and a handle of the three accounts. Before the rewrite it prints the
  length of each `text`, never a text. (https://github.com/xippios/sdk-x/issues/24)
- The error of a spent usage cap names `get_usage`, over MCP `x_get_usage`, which gives the day
  of the month on which the next billing cycle starts as `cap_reset_day`. `retry_after` stays 31
  days, the longest cycle, since X's refusal names no day.
  (https://github.com/xippios/sdk-x/issues/44)

### Fixed

- `scripts/record_fixture.py` counts 100 posts, the document's maximum, for a user's posts
  recorded without `max_results`, for which X documents no default, so that its estimate is an
  upper bound there too. It counted 10. (https://github.com/xippios/sdk-x/issues/72)

### Breaking

- `get_user_posts` and `get_list_posts` raise `AuthError` with X's words for a page without
  `data` whose every problem is `not-authorized-for-resource`, X's documented answer for a
  protected user's posts or a private List's, where they returned the page. Over MCP the tool
  answers with the error's text. (ADR-0002, https://github.com/xippios/sdk-x/issues/32)
- The HTTP route of `get_user_posts` is `POST /x/get_user_posts` with a JSON body, since its
  new `exclude` is a list, and a `GET` there is answered with 405. The body takes the
  arguments under their names, as that of `get_users` does.
  (https://github.com/xippios/sdk-x/issues/25)

## [0.3.0] - 2026-12-02

### Added

- A user has the fields `org_only` and `receives_your_chat`, and `UserField` the two values that
  ask for them, as version 2.175 of X's OpenAPI document has them. The wrappers of `xippios.x.api`
  take them in `user_fields`, while the tasks ask for the fields they asked for before.
  (https://github.com/xippios/sdk-x/issues/63)

### Changed

- The argument `max_results` of `get_user_posts` says that X documents no default for it and why
  the package's is 10: X bills each post returned, so a call without it costs at most 0.05 USD.
  The default and the request are the same as before.
  (sdk-core ADR-0060, https://github.com/xippios/sdk-core/issues/648,
  https://github.com/xippios/sdk-x/issues/71)
- The snapshot of X's documentation is of 2026-12-02, with version 2.175 of the OpenAPI document,
  which the description of each enumeration names with that day. X's prices of what the package
  reads are the same. (https://github.com/xippios/sdk-x/issues/54)
- What X does but never documents stands in `docs/upstream/OBSERVED.md`, each note with its request
  and its date, where it was spread over docstrings. The docstrings cite the note that they
  follow. (https://github.com/xippios/sdk-x/issues/52)
- A 429 of a rate limit carries in `retry_after` the seconds of X's header `retry-after`, which X
  now documents for every 429 and which counts to the reset of whichever limit blocked. Where it
  is missing, the wait is the longest of the limits that are spent, of 24 hours or of 15 minutes.
  Only the window of 15 minutes was read, so a limit of a day got the wait of the window.
  (https://github.com/xippios/sdk-x/issues/63)
- Over MCP the text of each argument stands in the tool's input schema, as the `description`
  of the argument, and the tool's own description ends before it, where it held them all.
  (sdk-core ADR-0063, https://github.com/xippios/sdk-core/issues/485)
- The MCP server's instructions are the package's own: each answer with data spends X credits,
  `x_get_users` gives the user ids that `x_get_user_posts` takes, and a page goes on with the
  `next_token` of the page before. They named `x_list_*` tools, which this server has not, and
  the description of `x_get_users` now names the tool that takes its ids.
  (https://github.com/xippios/sdk-x/issues/29)
- `meta.retrieved_at` is the time at which the client received X's answer, where it was the
  time at which the task built its result.
  (https://github.com/xippios/sdk-core/issues/479, https://github.com/xippios/sdk-x/issues/63)
- The README's `## Scope` states which of X's operations the package wraps and which it
  leaves out, and names each documented choice that a caller cannot make with its public
  issue. The README no longer promises `published_at` and `vintage`, which X states for no
  page. (https://github.com/xippios/sdk-x/issues/28,
  https://github.com/xippios/sdk-core/issues/611)
- A refusal that the package makes of a call as given ends with `Nothing was sent.`, as in
  `id: '@USDA' does not match [0-9]{1,19}. Nothing was sent.`, so a caller knows that it
  spent nothing. So does the refusal of an argument by a tool's schema, as in
  `expansions.0: Input should be 'most_recent_post_id'. Nothing was sent.`, while a route's
  schema answers the detail `<argument>: <message>` alone, as before. The class of each
  refusal, `InvalidRequestError`, is unchanged.
  (sdk-core ADR-0045, https://github.com/xippios/sdk-core/issues/481,
  https://github.com/xippios/sdk-x/issues/63)
- The decision on X as a metered, content-bearing source is this package's own record, where it
  was sdk-core's, and `CLAUDE.md` cites it. Its meaning came over unchanged, and its amendment of
  2026-12-02 states what this release changes of it. (ADR-0001, sdk-core ADR-0027,
  https://github.com/xippios/sdk-x/issues/58, https://github.com/xippios/sdk-x/issues/63)

### Fixed

- An argument that takes a list and gets none, as in `get_users(5)` or `expansions=5`, is
  refused before the request with `InvalidRequestError`, as in `usernames is a list of values,
  not one int. Nothing was sent.`, where a number raised a bare `TypeError`. A mapping, a set and a
  generator are refused likewise, and so is an empty `pagination_token` of
  `api.get_lists_members`, which was sent. (https://github.com/xippios/sdk-x/issues/69)
- An item of `usernames` that is not a string, as in `get_users([1])`, is refused with
  `InvalidRequestError` before the request, where it raised a bare `TypeError`. The tool and
  the route refused it already. (https://github.com/xippios/sdk-x/pull/67)
- The tools' descriptions and arguments and the router's OpenAPI document name a page of X's
  documentation by its public URL, as that of X's search operators for the syntax of `query`,
  where they named files of this repository, which the wheel does not ship.
  (https://github.com/xippios/sdk-x/issues/28)

### Removed

- `xippios.x.errors` leaves. The module held no class, and every error that the package raises
  is one of `xippios.core`. (https://github.com/xippios/sdk-x/issues/63)
- `scripts/probe_accounts.py`, the account probe of the repository, leaves with its tests,
  and nothing takes its place: whether a set of accounts still posts is measured by what is
  built on the package, from its tasks. The wheel never held it.
  (https://github.com/xippios/sdk-core/issues/474,
  https://github.com/xippios/sdk-x/issues/63)

### Breaking

- A call sends its request once, since X bills a read. A 429, a 5xx and a failed connection
  reach the caller at once, the 429 with the seconds to wait in `retry_after`, where the client
  sent the request up to four times and waited out a 429 of up to 30 s.
  (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/63)
- The package depends on `xippios-core~=0.5.0`, its extras likewise, is updated to
  sdk-template v0.5.0 and applies conventions 1.31. The `meta` of an answer holds core's two
  new fields, `names` and `notes`, which stay empty here, so the answer of a tool or a route
  leaves them out.
  (https://github.com/xippios/sdk-x/issues/60, https://github.com/xippios/sdk-x/issues/63)
- The nine endpoint wrappers of `xippios.x.api` return core's `Answer`, X's page as its
  `payload` beside its `retrieved_at`, where they returned the page itself. A caller of a
  wrapper reads `.payload`, while the tasks, the tools and the routes answer as before.
  (sdk-core ADR-0037, https://github.com/xippios/sdk-core/issues/479,
  https://github.com/xippios/sdk-x/issues/63)
- What identifies an answer stays positional, `usernames`, `id` and `query`, and every other
  argument is keyword-only: `get_user_posts(id, 50)` becomes
  `get_user_posts(id, max_results=50)`, and `get_usage(30)` becomes `get_usage(days=30)`. In
  `count_posts` the paging token stands before the times, as in the other tasks. The tools
  and the routes take their arguments by name, as before. (sdk-core ADR-0061,
  https://github.com/xippios/sdk-x/issues/63)
- `get_users` returns X's page where X finds none of the usernames, without `data` and with a
  problem in `errors` for each, as it does where X finds some, where `lookup_users` raised
  `NotFoundError`. `get_user_posts` and `get_list_posts` keep `NotFoundError` for the one
  user or List that X lacks. (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/63)
- `get_users(usernames, expansions=["most_recent_post_id"])` takes the place of
  `most_recent_post=True`: the argument carries X's name and X's value, and the request is
  the same. X's two other values, `affiliation` and `pinned_post_id`, are refused before the
  call. (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/62,
  https://github.com/xippios/sdk-x/issues/63)
- `lookup_users` is now `get_users`, with its tool `x_get_users` and its route
  `/x/get_users`, and no alias stands for the old name: `get_` is the family's verb for the
  answer of one operation. (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/63)
- `get_conversation_posts(conversation_id)` leaves with its tool `x_get_conversation_posts`
  and its route: it was one recent search whose query the package wrote.
  `search_recent_posts("conversation_id:<id>")` sends the same request, its tool shows that
  query, and it takes `start_time` and `end_time` besides. (sdk-core ADR-0060,
  https://github.com/xippios/sdk-x/issues/63)

## [0.2.0] - 2026-11-21

### Added

- `xippios.x.mcp` exports `build()`, the tool set of xippios-core's package contract with
  the tools' caps, `server`, built from it, and `ENV_VARS`, the variables the package
  reads, `X_API_KEY`, secret and required, so a host serves the package as `xippios-x-mcp`
  does. (https://github.com/xippios/sdk-core/issues/245)

### Changed

- `CLAUDE.md` and the docstrings and comments of the package, its scripts and its tests cite
  each decision by the pull request that took it, where they gave an internal label, a first
  name or a date, and a keyed script runs as `direnv exec .` from the clone or a worktree.
  The account probe's decision line opens with `Decision:`, the two scripts' `--help` and
  the skip of a live test in the nightly run name no label, and no task's docstring, so no
  MCP tool's description, changes. (https://github.com/xippios/sdk-x/issues/17)
- A tool's page past its byte bound keeps the rows that fit, its other fields whole, its
  `next_token` among them, with a note that counts the rows, where it came back as a note
  and a preview of its text that lost the `next_token`: minute counts over more than about
  14 hours keep 200 buckets, and 100 posts of mostly non-Latin text the posts that fit in
  128,000 bytes. That `next_token` leads past the rows the cut left out, which a call with
  fewer posts or a shorter range shows. A page that carries `errors` beside `data`, a
  lookup with a username X does not find among them, and a lookup whose `includes` alone
  pass the bound still come back as a note and a preview.
  (https://github.com/xippios/sdk-core/issues/131)
- `xippios-x-mcp` names itself in its usage line and its errors, an unknown option ending
  `xippios-x-mcp: error: unrecognized arguments: --bogus`, where they named the server,
  `xippios-x`. Its help says that `--allow-remote` changes nothing on this read server,
  which is not held to loopback, where it described the option of a write server.
  (https://github.com/xippios/sdk-core/issues/167)
- A tool's error answer sets `isError` on its result beside the text
  `error: <ErrorClass>: <message>`, X's refusal of a query and a `conversation_id` that is
  no post id among them, so a client tells a refusal from a page without reading the text,
  where the result was not flagged. (https://github.com/xippios/sdk-core/issues/168)
- A paged task's `meta.request` keeps the paging token as sent, `next_token` of
  `search_recent_posts`, `count_posts` and `get_conversation_posts` and `pagination_token`
  of `get_user_posts` and `get_list_posts`, where it read `REDACTED`, so a page's meta says
  which page it is. The token is X's cursor, not a credential.
  (https://github.com/xippios/sdk-core/issues/184)
- `scripts/record_fixture.py` writes a fixture with xippios-core's own writer and without
  the headers that only identify a request, X's `x-transaction-id` among them, so a new
  fixture needs no audited entry of the secret scan for it, where every recording carried
  one. The fixtures recorded before keep theirs.
  (https://github.com/xippios/sdk-core/issues/161,
  https://github.com/xippios/sdk-core/issues/125)
- A route answers an argument that its schema refuses, `granularity=week` sent to
  `/x/count_posts` say, as problem details before the task runs: HTTP 422,
  `application/problem+json`, the title `InvalidRequestError` and the detail
  `granularity: <message>`, without the value given, where FastAPI's own 422 listed its
  error details with the input. (https://github.com/xippios/sdk-core/issues/66)
- Adopts sdk-template v0.3.4, from v0.3.1, with conventions 1.27 and no new core minor: the
  floor stays `xippios-core~=0.3.0`, and no module or test changes. The README lists the
  documents a change follows under `## Documents`, and `CLAUDE.md` takes the place of
  `.claude/family.md`, which the update deletes, and cites sdk-core's records as
  `sdk-core ADR-NNNN`. (https://github.com/xippios/sdk-template/releases/tag/v0.3.4,
  https://github.com/xippios/sdk-x/issues/16)
- Adopted sdk-template v0.3.1 (conventions §15), with no new core minor: the floor stays
  `xippios-core~=0.3.0`. `.github/CODEOWNERS` is rendered from the template's answers and
  names the code owner whom GitHub asks to review a change to `.github/`, `CLAUDE.md`,
  `.claude/`, `pyproject.toml` or `.copier-answers.yml`; `.gitignore` leaves copier's
  `*.rej` and `*.orig` out; `.claude/family.md`, `/adopt-release`, `/release-prep` and the
  PR template no longer have the author of a pull request merge it.

### Breaking

- `xippios.x.params` and `xippios.x.enums` are gone, with the empty `reference/` directory
  and the script that would have filled them, since the package packages no list. They
  held none: `params.PACKAGED_LISTS` was an empty tuple and `enums` defined no
  enumeration. A caller that imported either drops the import; X's value sets stay the
  enumerations of `xippios.x.models`, `UserField`, `PostField` and `Granularity` among
  them. (https://github.com/xippios/sdk-template/issues/40,
  https://github.com/xippios/sdk-x/pull/49)
- A tool refuses an argument that it does not declare before it runs, whatever its value,
  where the argument was dropped and the tool ran without it: `x_get_user_posts` called
  with `maxresults` answers `error: InvalidRequestError: maxresults: Not an argument of
  this tool`, then names the five it takes, where it returned the default page of 10 posts
  and spent their credits. (https://github.com/xippios/sdk-core/issues/84)
- Adopts sdk-template v0.4.0, from v0.3.4, with `core_version=0.4.0`. The package depends
  on `xippios-core~=0.4.0`, its extras likewise, where it depended on `~=0.3.0`, follows
  conventions 1.28 and answers `has_reference_data=false`, as a source that packages no
  list does. (https://github.com/xippios/sdk-template/releases/tag/v0.4.0,
  https://github.com/xippios/sdk-x/issues/48)

## [0.1.0] - 2026-10-30

First release, on xippios-core 0.3.0 from PyPI (`~=0.3.0`), sdk-template v0.3.0 and
conventions 1.24, under ADR-0027, which sets the rules for X, the family's first
upstream that bills in money rather than by quota. It reads X API v2 with the app's
Bearer Token and posts nothing: seven read tasks, `lookup_users`, `get_user_posts`,
`search_recent_posts`, `count_posts`, `get_list_posts`, `get_conversation_posts` and
`get_usage`, each one request returning one page as X sends it, served as MCP tools and
HTTP routes over nine endpoint wrappers. Each call that returns data spends X credits at
the prices of X's pricing page, which each task's docstring names (the page states none
for `get_usage`), and the spending limit set in X's Developer Console is the hard stop:
a post task reads at most 100 posts a call, 0.50 USD, `lookup_users` at most 100 users,
1.00 USD (1.50 USD with their most recent posts), a count costs 0.010 USD a request, and
the nightly live run spends one lookup, about 0.010 USD. Posting and reads in a user's
context are not part of it. Nothing was published before, so the entries under Changed
record steps on the way to this release.

### Added

- Scaffold from [sdk-template](https://github.com/xippios/sdk-template): configured
  client for X API v2, empty task layer, MCP server and FastAPI router
  wired to it, test harness with core's family check, CI, the nightly live tests and
  the release train, in which a release PR's merge tags and publishes.
- The upstream documentation snapshot in `docs/upstream/`, fetched 2026-10-29: X API v2's
  OpenAPI document (version 2.173), the docs.x.com pages on pricing, usage and billing,
  the usage endpoint, rate limits, response codes and errors, fields, pagination, post
  counts and app-only Bearer Token authentication, and the X Developer Agreement and
  Developer Policy, each kept as served, refreshed on 2026-10-30 with the search
  operators page, which documents the query operators the tasks use;
  `scripts/refresh_upstream.py` reproduces it and regenerates `FETCHED.md`.
- The four read wrappers the account probe needs, one page each as the OpenAPI
  document's response model (`data`, `includes`, `errors`, `meta`):
  `api.get_users_by_usernames`, `api.get_posts_by_ids`, `api.get_users_posts` and
  `api.get_posts_counts_all`. Their parameters carry the document's names, which X takes
  (`post.fields`, `expansions=most_recent_post_id`, `referenced_posts`), and values outside
  the document's bounds are refused before the call. The models read both spellings X
  answers in, the document's and the guides' (`most_recent_tweet_id`, `tweet_count`,
  `includes.tweets`).
- `classify` maps X's answers to the error taxonomy: a 429 to `RateLimitError` with the
  wait until `x-rate-limit-reset` (15 minutes when it is missing), a usage cap to
  `RateLimitError` until the next billing cycle, a 400 to `InvalidRequestError`, a 404 to
  `NotFoundError`. A 200 that carries errors is returned as the page.
- `scripts/record_fixture.py`, the fixture recorder: it records from @XDevelopers, @USDA
  and @FAO only, prints its spend estimate first, and rewrites `text`, `description`, and
  the `name`, `username` and `location` of every user other than those three accounts
  before the fixture is written, counts as sent, within what the X Developer Agreement
  allows of content given to third parties; the recorded fixtures of the four wrappers.
- Four more read wrappers, one page each as the OpenAPI document's response model:
  `api.search_posts_recent` (recent search, with `SortOrder`), `api.get_posts_counts_recent`
  (post counts over the last seven days), `api.get_lists_posts` (the posts of a List's
  members) and `api.get_lists_members`, under the document's parameter names, values
  outside its bounds and two parameters of which it allows one refused before the call.
  Their fixtures are recorded from @USDA's posts and from a List @XDevelopers owns, the
  members' names, handles, locations and bios rewritten.
- `scripts/record_fixture.py` records the four new wrappers: a recent search only for
  `from:` one of @XDevelopers, @USDA and @FAO, alone or without reposts and replies, since
  a search returns the posts it matches; a List only when one of the three owns it; a
  List's members without their profile URL, which the rewrite does not cover.
- `scripts/probe_accounts.py`, the account probe: it reads the operator's account list,
  prints its spend estimate and call plan without a request, and only with `--spend
  --spend-cap` looks the accounts up, counts their posts and original posts by day over
  90 days and samples ten posts each, waiting out X's rate-limit windows and keeping every
  page in a same-day cache with a ledger of the day's spend; it writes a CSV and a
  Markdown report with the go, US-only or no-go decision under `.local/`, which git now
  ignores.
- The task layer, seven read tasks, each one request returning X's page as sent with its
  release metadata: `lookup_users` (users by username, with their most recent post on
  request), `get_user_posts`, `search_recent_posts` (512 characters of query at most),
  `count_posts` (post counts over the full archive by hour, upstream's default, day or
  minute, 1,024 characters of query at most), `get_list_posts`, `get_conversation_posts`
  (a conversation's posts of the last seven days) and `get_usage` (the project's post
  usage). Paging is the caller's, with the `next_token` of the previous page;
  `max_results` defaults to 10 and goes up to 100, and each docstring names the price per
  post, user or request. `meta.published_at` stays empty: X states no release time for a
  page, and each post carries its own creation time. A user or List id X does not find,
  or a lookup that finds nobody, raises `NotFoundError`.
- The MCP read server `xippios-x-mcp` and the FastAPI router serve the seven tasks as the
  tools `x_lookup_users`, `x_get_user_posts`, `x_search_recent_posts`, `x_count_posts`,
  `x_get_list_posts`, `x_get_conversation_posts` and `x_get_usage` and the routes under
  `/x/`. The post tools' results are capped at 128,000 bytes and `x_lookup_users`' at
  160,000, so a whole page of 100 posts or users comes back where its text is
  Latin-script (mostly non-Latin text can still be cut); the other tools keep the family's
  64 KB, which a month of hourly counts fits and minute counts over more than about 14
  hours pass. A cut's note names the tool's own parameters.
- `api.get_usage`, the wrapper of `GET /2/usage/tweets`, with the `Usage` models and
  `UsageField`; X answers in the OpenAPI document's shape, its counts as digit strings,
  read as numbers.
- `scripts/record_fixture.py` records `get_usage`, which has no price on X's pricing page,
  and a recent search for a conversation started by a post of @XDevelopers, @USDA or @FAO,
  its replies' text rewritten; the fixtures of one @USDA conversation and of seven days of
  usage.
- One live smoke test per task; the nightly run spends one billable call, the lookup of
  @XDevelopers, and the other six run on demand and locally.

### Changed

- `CLAUDE.md`: the credential is the app's Bearer Token, not the console's API Key; the
  rate-limit row names X's documented 15-minute windows beside the self-imposed pace; the
  fixtures path is `<wrapper>/<case>.json`; the X API v2 specifics hold spend, the
  fixtures decision with the Developer Agreement's clause, the nightly live run, the
  operator-only `.local/` and the paths, names and errors the snapshot states; then the
  names the wire takes and answers in, the recorder's rules and `classify`'s mapping; then
  the probe, and the nightly run keyless until the probe's go.
- README: the Bearer Token in the key sentence, and the X Developer Agreement and
  Developer Policy as the terms data comes under.
- The fixture `get_posts_by_ids/most_recent_three` is recorded again for the same three
  posts without the `referenced_posts` expansion: it holds the three accounts' posts only,
  and no fixture carries a post or profile of another account. The recorder admits one
  expansion, `most_recent_post_id`, which brings a post of the requested user and no
  profile; the wrappers keep every expansion the OpenAPI document lists.
- The hand-written enums (`UserField`, `PostField`, `UserExpansion`, `PostExpansion`,
  `Granularity` and the schemas' value lists) name in their docstrings, which an MCP
  tool's input schema shows, the OpenAPI document's list they come from, its version and
  the snapshot's date.
- The account probe reads its list bare or under the one key `accounts:`, and refuses any
  other shape by its type. Its list errors print no value from the list: an entry with
  unknown fields is named by its position and their count, and where an unquoted comma
  split a value in a one-line record, by the field to quote, `why` say; a list that is not
  UTF-8 text is refused by its path, without a traceback. `CLAUDE.md` says how the list is
  written.
- `CLAUDE.md`: the task layer (the tasks, their spend per call, fields, query limits,
  paging, absence, metadata, the `published_at` rule and the MCP caps), the nightly live
  run's rule and the recorder's conversation guard; README: the example, the MCP notes and
  the status table of the seven tasks.
