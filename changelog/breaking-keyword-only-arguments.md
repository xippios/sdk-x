- What identifies an answer stays positional, `usernames`, `id` and `query`, and every other
  argument is keyword-only: `get_user_posts(id, 50)` becomes
  `get_user_posts(id, max_results=50)`, and `get_usage(30)` becomes `get_usage(days=30)`. In
  `count_posts` the paging token stands before the times, as in the other tasks. The tools
  and the routes take their arguments by name, as before. (sdk-core ADR-0061,
  https://github.com/xippios/sdk-x/issues/63)
