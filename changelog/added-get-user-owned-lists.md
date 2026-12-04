- `get_user_owned_lists(id, *, max_results, pagination_token)`, over MCP
  `x_get_user_owned_lists`, reads one page of the Lists that a user owns, each with every
  `list.fields` value, at 0.005 USD a List and 10 a page by default, where X's own default is 100.
  A user that X does not have raises `NotFoundError`, and the List ids are those that
  `get_list_posts` and `get_list_members` take. The wrappers `get_users_owned_lists` and
  `get_users_followed_lists` stand beside it, and the followed Lists have no task, since X
  answered their request with HTTP 403, `client-not-enrolled`. (ADR-0001,
  https://github.com/xippios/sdk-x/issues/27, https://github.com/xippios/sdk-x/issues/92)
