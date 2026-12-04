- `get_user_posts`, `search_recent_posts`, `count_posts` and `count_recent_posts` take `since_id`
  and `until_id`, so that a call reads only the posts newer or older than one read already;
  `get_user_posts` also takes `exclude`, which leaves out `replies`, `retweets` or both, and
  `search_recent_posts` `sort_order`. A `since_id` not below `until_id` of a user's posts, and
  an id beside its time in the search, are refused before the request, as X's OpenAPI document
  states. (https://github.com/xippios/sdk-x/issues/25)
