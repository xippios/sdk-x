- `get_user_owned_lists(id, *, max_results, pagination_token)` and `get_user_followed_lists`, over
  MCP `x_get_user_owned_lists` and `x_get_user_followed_lists`, read one page of the Lists that a
  user owns or follows, each List with every `list.fields` value, at 0.005 USD a List. Their ids
  are those that `get_list_posts` and `get_list_members` take. A page holds 10 Lists by default,
  where X's own default is 100, since X bills each List returned, and a user that X does not have
  raises `NotFoundError`. (ADR-0001, https://github.com/xippios/sdk-x/issues/27)
