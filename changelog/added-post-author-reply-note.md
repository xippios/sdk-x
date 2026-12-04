- Each post that `get_user_posts`, `get_posts`, `search_recent_posts` and `get_list_posts`
  return, and the most recent post that `get_users` brings with `expansions`, carries its
  `author_id`, the `in_reply_to_user_id` of a reply, its `referenced_posts`, the type and id of
  each post that it reposts, quotes or replies to, and a long post's whole text in `note_post`.
  A repost's type is `reposted`, as X sends it, beside the document's `retweeted`. The MCP cap of
  the post tools is 140,000 bytes, so that a page of 100 posts still comes whole. (ADR-0003,
  https://github.com/xippios/sdk-x/issues/24, https://github.com/xippios/sdk-x/issues/95)
