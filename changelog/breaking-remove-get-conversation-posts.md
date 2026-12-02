- `get_conversation_posts(conversation_id)` leaves with its tool `x_get_conversation_posts`
  and its route: it was one recent search whose query the package wrote.
  `search_recent_posts("conversation_id:<id>")` sends the same request, its tool shows that
  query, and it takes `start_time` and `end_time` besides. (sdk-core ADR-0060,
  https://github.com/xippios/sdk-x/issues/63)
