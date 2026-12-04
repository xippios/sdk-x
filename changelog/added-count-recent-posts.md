- `count_recent_posts(query, *, granularity, next_token, start_time, end_time)`, over MCP
  `x_count_recent_posts`, counts the posts of the last seven days by day, hour or minute, at
  0.005 USD a request, half the price of `count_posts`. It refuses a query of more than 512
  characters before the request, the length that X's pages give the recent counts.
  (https://github.com/xippios/sdk-x/issues/22)
