# ADR-0002: Where the problems of an HTTP 200 page become an error

Status: Accepted · Date: 2026-12-04 · Decided by https://github.com/xippios/sdk-x/issues/101 ·
Amended 2026-12-27 by https://github.com/xippios/sdk-x/issues/89 ·
Amended 2026-12-27 by https://github.com/xippios/sdk-x/issues/40

## Context

X answers a request whose path names one user or one List with HTTP 200 and a page without
`data` whose `errors` say why: `resource-not-found` for an id that X does not have
(`docs/upstream/OBSERVED.md`, "An unknown id in the path is a 200 without data"), and
`not-authorized-for-resource`, X's documented problem for "private/protected content"
(`docs/upstream/pages/response-codes-and-errors.md`). The same HTTP 200 carries a problem for
each username or id that a lookup does not find, beside the users or posts that it finds (the
page's "Partial errors").

sdk-core's conventions §5 gives `AuthError` for 401 and 403, and `NotFoundError` for a 404 or
for an empty answer where upstream signals absence, for a task that returns one record (sdk-core
ADR-0061, decision 6). Its §6 has a source map its error shapes once, in `classify`. Its words do
not settle the problems of a successful page. The conventions check on the range of 0.4.0 named
the case one to settle rather than a broken rule (finding 2,
https://github.com/xippios/sdk-x/pull/94#issuecomment-7419407574;
https://github.com/xippios/sdk-x/issues/96). `_absent` came with
https://github.com/xippios/sdk-x/issues/63, and `_withheld` with
https://github.com/xippios/sdk-x/issues/32.

## Decision

1. **`classify` maps the error answers alone.** A 2xx is never an error there, and each wrapper
   returns X's page as sent, its `errors` included (sdk-core ADR-0028).
2. **A task that names one user or List decides on absence.** `get_user_posts`,
   `get_user_owned_lists` and `get_list_posts` raise `NotFoundError` with X's words for a page
   without `data` whose every problem is `resource-not-found` (`_absent` in `tasks.py`), as a
   task that returns one record answers no data (conventions §5; sdk-core ADR-0061, decision 6).
3. **A task that names one user or List decides on withheld posts.** `get_user_posts` and
   `get_list_posts` raise `AuthError` with X's words for a page without `data` whose every
   problem is `not-authorized-for-resource` (`_withheld` in `tasks.py`). X refuses the key access
   to the posts, as with a 401 or a 403. The error's `status` is 200, the status that X sent, and
   its text names the request's method and path and the HTTP 200 (conventions §5). Where X
   answers with a 403 instead, core's mapping raises `AuthError` too, so a caller catches one
   class for both forms.
4. **Every other HTTP 200 page is returned as sent.** That covers a page with `data` beside
   `errors` and a page whose problems are of more than one type. It also covers the lists of
   `get_users`, `get_users_by_ids` and `get_posts`, and every page of `get_list_members`, since
   no recording holds X's answer for the members of a List that it lacks (conventions §10).

Rejected:

- both errors in `classify`: it sees the response alone, so the wrappers would raise on an HTTP
  200, against sdk-core ADR-0028, and it would need a table of paths to leave `get_list_members`
  and the partial errors of `get_users` alone;
- a withheld page returned as sent, as 0.3.0 did, which reverses
  https://github.com/xippios/sdk-x/issues/32.

## Consequences

- The code stands as it is. The docstrings of `classify`, of `tasks.py`, of `_absent` and of
  `_withheld` cite this record.
- A caller who catches `AuthError` reads a `status` of 200 for a withheld page, and 401 or 403
  for a key that X refuses.
- No recording holds the withheld page, so the tests build it in the shape of the recorded answer
  for an unknown id (conventions §10, kind 2). A recording of X's answer for a protected account
  would replace the built answer, and if it shows another form, this record changes with it.

## Amendment 2026-12-27

Amended by https://github.com/xippios/sdk-x/issues/89: a recording holds X's answer for the
members of a List that it lacks. X answers them as it answers that List's posts, with HTTP 200, no
`data` and one `resource-not-found` problem (`docs/upstream/OBSERVED.md`, "An unknown id in the path
is a 200 without data"). The text above keeps the words of its day, and these points of it change:

- **Decision 2, the tasks that decide on absence.** `get_list_members` is the fourth of them. It
  raises `NotFoundError` with X's words for a page without `data` whose every problem is
  `resource-not-found`, where 0.4.0 returned the page.
- **Decision 4, the pages returned as sent.** `get_list_members` returns its other pages as sent:
  one with `data` beside `errors`, one whose problems are of more than one type, and one whose
  every problem is `not-authorized-for-resource`, since decision 3 names the tasks that return
  posts alone.

`classify` still takes neither error. It would need its table of paths for the lookups, whose page
without `data` is returned as sent.

## Amendment 2026-12-27, a List by its id

Amended by https://github.com/xippios/sdk-x/issues/40: `get_list` returns one List by its id. X
answers an id that no List has as it answers that List's posts and members, with HTTP 200, no
`data` and one `resource-not-found` problem (`docs/upstream/OBSERVED.md`, "An unknown id in the path
is a 200 without data"). The text above keeps the words of its day, and these points of it change:

- **Decision 2, the tasks that decide on absence.** `get_list` is the fifth of them. It returns one
  record, and raises `NotFoundError` with X's words for an answer without `data` whose every
  problem is `resource-not-found`.
- **Decision 4, the pages returned as sent.** `get_list` returns its other answers as sent, as
  `get_list_members` does, one whose every problem is `not-authorized-for-resource` among them,
  since decision 3 names the tasks that return posts alone.
