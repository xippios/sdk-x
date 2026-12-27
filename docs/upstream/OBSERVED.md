# What X API v2 does but never documents

Notes, written by hand, on what X does that no file of this snapshot states, or that a file of
it states otherwise (sdk-core's conventions §3, sdk-core ADR-0028). The OpenAPI document under
`openapi/` is the reference for names, parameters and bounds, and the pages under `pages/` for
prices, limits and errors. The names that an answer takes, its shape where X finds nothing, and
the limits that X reports come from the wire, and the modules under `src/xippios/x/` cite the
note that they follow by its heading. `scripts/refresh_upstream.py` neither writes nor checks
this file, and the `FETCHED.md` that it writes lists the file in a row of its own.

Each note ends with its probe: the date, the request, and the sample, a recording under
`tests/fixtures/` whose `recorded_at` gives the day and whose `date` header gives the time that X
answered. A request that kept no answer is described in words. The notes moved here on 2026-12-02
from the docstrings of the package and from the snapshot script, and no request of the API was
sent to write them.

## Names

### The names in an answer follow the request

The OpenAPI document writes `post` where X's guides write `tweet`, and an answer comes in either.
A request with `post.fields` is answered in the document's names: `most_recent_post_id`,
`includes.posts`, `edit_history_post_ids`, `repost_count`, and `post_count` in a user's metrics.
A request without it is answered in the guides' names: `most_recent_tweet_id`, `includes.tweets`,
`edit_history_tweet_ids` and `tweet_count`, an expansion in the document's name,
`expansions=most_recent_post_id`, among its parameters or not. No page says which names a
request gets.

Probe: 2026-10-29, `GET /2/users/by` with `expansions=most_recent_post_id`, without `post.fields`
and with it, the second again on 2026-12-04 with the fields of
https://github.com/xippios/sdk-x/issues/24; samples
`tests/fixtures/get_users_by_usernames/three_accounts.json` and
`tests/fixtures/get_users_by_usernames/xdevelopers_post_fields.json`. The other operations agree,
as `tests/fixtures/get_lists_members/xdevelopers_list_ten.json` without it and
`tests/fixtures/get_users_posts/usda_ten.json` with it.

### The author, the reply and the reference are taken in post.fields

The OpenAPI document lists `author_id`, `in_reply_to_user_id` and `referenced_posts` among the
expansions of a post and not among the values of `post.fields`, though its `Post` has the three
fields. X takes them in `post.fields` all the same, and answers each post with its `author_id`, a
reply with its `in_reply_to_user_id` and a `replied_to` reference, and a repost or a quote with
its reference, each an id and a type, with no object in `includes`. The guide on fields writes them
in `tweet.fields`.

Probe: 2026-12-04, `GET /2/users/{id}/tweets` of @USDA with the four fields
`author_id,in_reply_to_user_id,referenced_posts,note_post` beside the tasks' others in
`post.fields`, answered with HTTP 200, and the recordings that followed with the same fields;
samples `tests/fixtures/get_users_posts/usda_ten.json`,
`tests/fixtures/get_users_posts/xdevelopers_hundred.json` and
`tests/fixtures/search_posts_recent/usda_conversation.json`.

### A repost is referenced as reposted

The document gives the type of a reference as one of `retweeted`, `quoted` and `replied_to`. X
types a repost `reposted`, in each answer to a request with `post.fields`.

Probe: 2026-12-04, the requests of the note above; samples
`tests/fixtures/get_users_posts/usda_ten.json`, whose page holds one repost, and
`tests/fixtures/get_users_posts/xdevelopers_hundred.json`, whose page of 100 holds 58 reposts, 29
replies and 5 quotes.

### The post counts answer in the names of the guides

The two counts operations take no `post.fields`, and X answers them with `tweet_count` in each
bucket and `total_tweet_count` in `meta`, as the guide on post counts shows them. The OpenAPI
document names them `post_count` and `total_post_count`.

Probe: 2026-10-29, `GET /2/tweets/counts/all` and `GET /2/tweets/counts/recent` by day; samples
`tests/fixtures/get_posts_counts_all/usda_by_day.json` and
`tests/fixtures/get_posts_counts_recent/usda_by_day.json`.

### The expansion of referenced posts is taken under its document name

`expansions=referenced_posts`, the document's name, was answered with HTTP 200, with
`referenced_posts` in a post and the posts themselves in `includes.posts`. The guide on fields
writes `referenced_tweets.id` and `referenced_tweets`.

Probe: 2026-10-29, `GET /2/tweets` with three ids, `post.fields` and
`expansions=referenced_posts`. The answer is no fixture, since it brought another account's post:
https://github.com/xippios/sdk-x/pull/4 recorded the same ids again the same day without the
expansion, and they were recorded once more on 2026-12-04 with the field `referenced_posts` in
its place, as `tests/fixtures/get_posts_by_ids/most_recent_three.json`.

## Answers

### An unknown id in the path is a 200 without data

A user id or a List id that X does not have is answered with HTTP 200, a `resource-not-found`
problem in `errors` and no `data`, its detail `Could not find user with id: [<id>].` or `Could not
find list with id: [<id>].`. The page on errors documents a 404 for a resource that does not
exist, and problems in a 200 only beside the `data` of the resources found.

Probe: 2026-10-29, `GET /2/users/{id}/tweets` and `GET /2/lists/{id}/tweets` with the id
9000000000000000000, the first again on 2026-12-04 with the fields of
https://github.com/xippios/sdk-x/issues/24, on 2026-12-04 `GET /2/users/{id}/owned_lists` with the
same id and every `list.fields` value, and on 2026-12-27 `GET /2/lists/{id}/members` with the same
id, `max_results=1` and the `user.fields` that `get_list_members` asks for, and `GET /2/lists/{id}`
with the same id and every `list.fields` value; samples
`tests/fixtures/get_users_posts/unknown_id.json`, `tests/fixtures/get_lists_posts/unknown_id.json`,
`tests/fixtures/get_users_owned_lists/unknown_id.json`,
`tests/fixtures/get_lists_members/unknown_id.json` and
`tests/fixtures/get_lists_by_id/unknown_id.json`.

### The Lists that a user follows are refused to the app's Bearer Token

The OpenAPI document lists the Bearer Token among the security of
`GET /2/users/{id}/followed_lists`, as it does for `GET /2/users/{id}/owned_lists`, and the
pricing page prices the read of a List. X answered the first with HTTP 403, the type
`client-forbidden`, the title `Client Forbidden`, the reason `client-not-enrolled` and the
`required_enrollment` `Appropriate Level of API Access`, while it answered the second, sent with
the same key a second before, with HTTP 200. The page on rate limits lists no `GET` of the
operation, only its `POST` and `DELETE`, and the pricing page names it among the Owned Reads,
cheaper where the id is that of the authenticated user who owns the app.

Probe: 2026-12-04, `GET /2/users/{id}/followed_lists` of @XDevelopers with `max_results=5` and
every `list.fields` value, after `GET /2/users/{id}/owned_lists` of the same account; samples
`tests/fixtures/get_users_followed_lists/xdevelopers_five.json` and
`tests/fixtures/get_users_owned_lists/xdevelopers_ten.json`.

### The Lists of a user come without their owner

The document's `List` has an `owner_id`, which `list.fields` does not name and the one expansion
of a List, `owner_id`, does. A request with every `list.fields` value and no expansion is
answered with each List's `id`, `name`, `description`, `created_at`, `follower_count`,
`member_count` and `private`, and no `owner_id`. One List read by its id comes with the same seven.

Probe: 2026-12-04, `GET /2/users/{id}/owned_lists` of @XDevelopers with every `list.fields` value,
and on 2026-12-27 `GET /2/lists/{id}` of one of them, likewise; samples
`tests/fixtures/get_users_owned_lists/xdevelopers_ten.json` and
`tests/fixtures/get_lists_by_id/xdevelopers_list.json`.

### The text of a long post is cut

The document calls `note_post` "The full content of the Post" and says nothing of `text` beside
it. X sends `note_post` for a long post, and its `text` then holds the beginning: in 18 such posts
`text` held 278 to 311 characters, as Python counts them, and `note_post` 282 to 1,926, in three
of them as many as `text`. Posts without `note_post` held up to 302 characters, so 280 as Python
counts them is no bound of `text`. A `note_post` carries its own hashtags, mentions and URLs in
`entities`.

Probe: 2026-12-04, the recordings with `note_post` in `post.fields`: the lengths are those that
the recorder printed before its rewrite, which the samples do not keep; samples
`tests/fixtures/get_users_posts/usda_ten.json`,
`tests/fixtures/search_posts_recent/usda_ten_page_2.json` and
`tests/fixtures/get_lists_posts/xdevelopers_list_ten.json`, whose page holds the post of 1,926.

### A refused parameter is explained in errors and not in the detail

The page on errors shows a refusal whose `detail` says what is wrong. In each HTTP 400 that was
seen the `detail` is one sentence, `One or more parameters to your request was invalid.`, and
`errors` explains it, each entry a `message` with the `parameters` as sent. The message names the
rule, as in `does not match ^[A-Za-z0-9_]{1,15}$` or `is not one of [minute,hour,day]`, and for a
query that X cannot parse it is the parser's, with the position. A key that X does not know is
answered with HTTP 401, the type `about:blank` and no `errors`, a `status` beside the page's
fields, and without the `x-rate-limit` headers that every other recorded answer carries.

Probe: 2026-10-29, `GET /2/users/by` with a username of 21 characters and with a key that is none,
`GET /2/tweets/counts/all` and `GET /2/tweets/counts/recent` with `granularity=week`, and
`GET /2/tweets/search/recent` with the query `(from:USDA`, and on 2026-12-27
`GET /2/tweets/search/all` with the same query; samples
`tests/fixtures/get_users_by_usernames/username_too_long.json`,
`tests/fixtures/get_users_by_usernames/wrong_key.json`,
`tests/fixtures/get_posts_counts_all/granularity_week.json`,
`tests/fixtures/get_posts_counts_recent/granularity_week.json`,
`tests/fixtures/search_posts_recent/unbalanced_parenthesis.json` and
`tests/fixtures/search_posts_all/unbalanced_parenthesis.json`.

### A search returns the earlier versions of an edited post

An edited post has one id for each version, and each version carries the whole
`edit_history_post_ids`. The recent search returns the earlier versions as posts of their own,
beside the last one. The posts of a user hold the last version alone.

Probe: 2026-10-29, `GET /2/tweets/search/recent` with the query `from:USDA` and `GET
/2/users/{id}/tweets` of the same account; again on 2026-12-04, whose search page holds
2128530701696082035 and 2128530567272464417 beside 2128530893597811094, and whose page of the
user's posts holds the last alone; samples `tests/fixtures/search_posts_recent/usda_ten.json` and
`tests/fixtures/get_users_posts/usda_ten.json`.

### The buckets of a page of counts run oldest first

The page on pagination gives reverse chronological order for all results, "within and across
pages" (`pages/pagination.md`, "Result ordering"). The archive counts keep to it across pages:
`next_token` leads to the 31 days before the first bucket, and 31 days are a page, as the guide
on post counts says (`pages/post-counts.md`). Within a page they depart from it, and the buckets
run oldest first. The first page ended ten seconds before X answered, so its last bucket is part
of a day. `total_tweet_count` is the sum of the page and not of the query.

Probe: 2026-10-29, `GET /2/tweets/counts/all` with `granularity=day` and
`start_time=2026-07-31T00:00:00Z`; samples `tests/fixtures/get_posts_counts_all/usda_by_day.json`,
answered at 15:44:23 UTC, whose last bucket ends at 15:44:13, and
`tests/fixtures/get_posts_counts_all/usda_originals_by_day.json`, answered at 15:44:41, whose last
bucket ends at 15:44:31. Again on 2026-12-04 with `granularity=hour` and
`start_time=2026-10-25T00:00:00Z`: a page of 744 buckets from 2026-11-03T12:00:00Z that ends ten
seconds before X answered, and its `next_token` the 228 buckets before it, to the start time;
samples `tests/fixtures/get_posts_counts_all/usda_by_hour.json` and
`tests/fixtures/get_posts_counts_all/usda_by_hour_page_2.json`.

### Archive counts without a start time return the newest page

Without `start_time` X chooses the range of the archive counts, and no page says which. The one
request seen returned a page that ended at about the time of the request.

Probe: 2026-10-30, `GET /2/tweets/counts/all` with the query `from:XDevelopers` and
`granularity=hour`, the request of `test_count_posts` in `tests/test_live.py`. The live run kept
no answer.

### Archive counts since a post count the post itself

The OpenAPI document gives `since_id` of the counts a pattern and no description. With
`since_id` and no `start_time`, the archive counts began at that post's creation time, to the
second and not at an hour, and ended ten seconds before X answered, in one page without
`next_token`. Their first bucket counted one post, the post of `since_id` itself: the recent
search since the same id found no post, and so leaves that post out, and no later post of the
account came in between.

Probe: 2026-12-04, `GET /2/tweets/counts/all` with the query `from:USDA`, `granularity=hour` and
`since_id=2128575426490441855`, @USDA's newest post, created at 19:41:43 UTC on 2026-12-03;
sample `tests/fixtures/get_posts_counts_all/usda_since_newest.json`, answered at 14:34:03 UTC,
whose 20 buckets run from 19:41:43 on 2026-12-03 to 14:33:53, the first counting 1 and the others
0. The search of `from:USDA` since that id, answered at 14:34:02, found none,
`tests/fixtures/search_posts_recent/usda_since_by_relevancy.json`, and @USDA's posts without
replies and reposts, answered at 14:34:01, have that post as their newest,
`tests/fixtures/get_users_posts/usda_originals_ten.json`.

### Recent counts by day are eight buckets

Without a time the recent counts ended ten seconds before X answered and began at the same second
seven days earlier. So by day they are eight buckets, the first and the last of them part of a
day. They run oldest first, as those of a page of the archive do, and there is no `next_token`.

Probe: 2026-10-29, `GET /2/tweets/counts/recent` with `granularity=day` and no time; sample
`tests/fixtures/get_posts_counts_recent/usda_by_day.json`, answered at 20:22:04 UTC, whose buckets
run from 20:21:54 on 2026-10-22 to 20:21:54 on 2026-10-29.

## Limits

### The lookup by username has a higher limit than its page gives

X reported `x-rate-limit-limit: 2000` on `GET /2/users/by`, where the page on rate limits lists
300 in 15 minutes for an app. On the eight other operations that the package wrapped then the
header and the page agreed, and so they do on `GET /2/users` and `GET /2/users/{id}/owned_lists`,
300 and 15, and on `GET /2/tweets/search/all` and `GET /2/lists/{id}`, 300 and 75.

Probe: 2026-10-29, `GET /2/users/by`; samples
`tests/fixtures/get_users_by_usernames/three_accounts.json` and the three other answers beside it
that carry the header. Again on 2026-12-04, `GET /2/users` and `GET /2/users/{id}/owned_lists`;
samples `tests/fixtures/get_users_by_ids/three_accounts.json` and
`tests/fixtures/get_users_owned_lists/xdevelopers_ten.json`. Again on 2026-12-27,
`GET /2/tweets/search/all` and `GET /2/lists/{id}`; samples
`tests/fixtures/search_posts_all/usda_ten.json` and
`tests/fixtures/get_lists_by_id/xdevelopers_list.json`.

### The credit balance has a limit that the page does not list

The page on rate limits lists no limit for `GET /2/usage/credits`. X reported
`x-rate-limit-limit: 30` on it, with the reset 15 minutes after the request. Its 403 to the Lists
that a user follows carried `x-rate-limit-limit: 40000`, for an operation whose `GET` the page
does not list either.

Probe: 2026-12-04, `GET /2/usage/credits`, then `GET /2/users/{id}/followed_lists` two seconds
later; samples `tests/fixtures/get_usage_credits/balance.json` and
`tests/fixtures/get_users_followed_lists/xdevelopers_five.json`.

### A spent window is refused with a 429 of the generic type

X answered 30 requests of `GET /2/usage/credits` with HTTP 200, `x-rate-limit-remaining` falling
from 29 to 0, and refused the 31st with HTTP 429. All 31 answers gave the same `x-rate-limit-reset`,
so the window is fixed and does not move on with each request. The body has the fields of the
example on the page on rate limits, with the `limit_scope` `app` and the `limit_window` `15m`, and
its type is `about:blank`, as in that example. The page on errors lists the type
`rate-limit-exceeded` for an exceeded rate limit, which this refusal does not carry, so its status
tells the rate limit and its type does not. The header `retry-after`, 868, is the `retry_after` of
the body and the seconds from the answer's `date` to the reset.

Probe: 2026-12-27, `GET /2/usage/credits` 31 times, 30 by `scripts/reach_rate_limit.py` at one
request a second and the last by `scripts/record_fixture.py`; sample
`tests/fixtures/get_usage_credits/rate_limited.json`, the last, answered at 11:03:38 UTC. The status
and the headers of the 30 before it are those that the script printed, and none of those answers was
kept.

## The documentation

### The scope lists of the OpenAPI document come in a new order on each request

X serves the OAuth 2.0 scope lists of the document's `security` requirements in another order on
each request, and nothing else differs. A write run of the snapshot script writes the body as it
was fetched, so a refresh shows reordered lists, and `--check` compares the document with the
lists sorted.

Probe: 2026-10-29, two fetches of `https://api.x.com/2/openapi.json`; again on 2026-12-02, the
capture that `docs/upstream/FETCHED.md` records and the `--check` 35 seconds after it, whose
bodies differed in that order alone.

### The Last-Modified of a documentation page is not its last change

docs.x.com sends no ETag, and a Last-Modified that moves while a page stands. `--check` names one
that moved and counts it as no difference. The time is taken, as an inference, for that at which
a cache rendered the page. The API sends neither header for the OpenAPI document.

Probe: 2026-10-29, the page that `pages/oauth-2-0.md` keeps, which at 14:38 UTC carried the
Last-Modified 14:20:07 UTC beside an Age of 44,585 seconds; again on 2026-12-02, the capture that
`docs/upstream/FETCHED.md` records, where that page, `pages/application-only.md` and
`terms/developer-agreement.md` have the bytes of the capture of 2026-10-30 and a Last-Modified of
the new day.

### The licence of the OpenAPI document leads to a missing page

The document's `info.license` and `info.termsOfService` give
`https://developer.x.com/en/developer-terms/agreement-and-policy.html`. It redirects with HTTP 307
to `https://docs.x.com/developer-terms/agreement-and-policy.html`, which answered 404. The two
documents that it names, the X Developer Agreement and the X Developer Policy, are the pages kept
under `terms/`.

Probe: 2026-10-29, the two addresses, requested by hand. No answer was kept.
