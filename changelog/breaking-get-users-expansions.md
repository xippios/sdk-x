- `get_users(usernames, expansions=["most_recent_post_id"])` takes the place of
  `most_recent_post=True`: the argument carries X's name and X's value, and the request is
  the same. X's two other values, `affiliation` and `pinned_post_id`, are refused before the
  call. (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/62,
  https://github.com/xippios/sdk-x/issues/63)
