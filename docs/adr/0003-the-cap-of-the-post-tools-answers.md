# ADR-0003: The cap of the post tools' answers

Status: Accepted · Date: 2026-12-04 · Decided by https://github.com/xippios/sdk-x/issues/101 ·
Amended 2026-12-27 by https://github.com/xippios/sdk-x/issues/39

## Context

This record changes decision 4 of ADR-0001 in part, and the status of ADR-0001 names it. The rest of ADR-0001 stands as written.

Decision 4 of ADR-0001 gave the post tools a byte cap of 128,000, so that a whole page of 100
posts returns with its `next_token`. It gave `lookup_users`, now `get_users`, 160,000, whose 100
users fit, about 70 of them with their most recent posts. Its amendment of 2026-12-02 counted
three post tools, since a conversation is a query of `search_recent_posts`.

Two changes of 0.4.0 left those figures behind. `get_posts` became a fourth post tool
(https://github.com/xippios/sdk-x/issues/21, in https://github.com/xippios/sdk-x/pull/88). The
fields of https://github.com/xippios/sdk-x/issues/24 make a post about 125 bytes longer, so 100
posts no longer fit 128,000 bytes. https://github.com/xippios/sdk-x/pull/90 raised the cap to
140,000 bytes in [cadca06](https://github.com/xippios/sdk-x/commit/cadca065d72711d83911d7963e16d8169b4453b5),
and `MCP_CAPS` has held it since, without a change of the record. The conventions check on the
range of 0.4.0 found the gap (finding 4,
https://github.com/xippios/sdk-x/pull/94#issuecomment-7419407574;
https://github.com/xippios/sdk-x/issues/98).

## Decision

1. **The post tools' cap.** Four tools return posts: `get_user_posts`, `get_posts`,
   `search_recent_posts` and `get_list_posts`. Each keeps 140,000 bytes in place of decision 4's
   128,000, so that a whole page of 100 posts with the fields that the tasks ask for returns with
   its `next_token`, for text in Latin script. Measured on the recorded fixtures, 100 posts take
   100 x (960 + 125 + 302) + 600 = 139,300 bytes. A long post's `note_post`, its whole text, can
   pass the bound with a few posts, and the page is cut with the note.
2. **The users with their posts.** `get_users` and `get_users_by_ids` keep 160,000 bytes, which
   hold 100 users. With `expansions`, about 65 users fit with their most recent posts, in place of
   decision 4's about 70, since each post is longer by the same fields.

What else decision 4 says stands: one page per call, the bound of a call's spend, the nouns, and
the family's default cap for the counts and the usage (sdk-core ADR-0038, decision 4).

## Consequences

- The code does not change: `MCP_CAPS` and its docstring in `tasks.py` hold these figures and
  their arithmetic, and the README's `## MCP` states them.
- A change of `USER_FIELDS` or `POST_FIELDS` measures the caps again on the fixtures, and a cap
  that moves is recorded as this one is.

## Amendment 2026-12-27

Amended by https://github.com/xippios/sdk-x/issues/39: `search_all_posts`, the search of the whole
archive, returns posts too. The text above keeps the words of its day, and this point of it
changes:

- **Decision 1, the post tools.** Five tools return posts, `search_all_posts` beside the four. It
  asks for the same post fields and for 100 posts at most, where X takes up to 500 on this search,
  so the arithmetic of decision 1 holds for its page and it keeps the same 140,000 bytes. A larger
  page would need a cap of its own (https://github.com/xippios/sdk-x/issues/117).
