- `get_user_posts`, `search_recent_posts`, `count_posts` and `count_recent_posts` take `since_id`
  and `until_id`, which bound a page or a count by post ids, `get_user_posts` also `exclude`,
  which leaves out `replies`, `retweets` or both, and `search_recent_posts` also `sort_order`. A
  `since_id` not below `until_id` of a user's posts, and an id beside its time in the search, are
  refused before the request, as X's OpenAPI document states. X's archive count since a post,
  without a start time, starts at that post and counts it.
  (https://github.com/xippios/sdk-x/issues/25)
