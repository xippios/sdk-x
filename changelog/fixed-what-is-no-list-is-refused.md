- An argument that takes a list and gets none, as in `get_users(5)` or `expansions=5`, is
  refused before the request with `InvalidRequestError`, as in `usernames is a list of values,
  not one int. Nothing was sent.`, where a number raised a bare `TypeError`. A mapping, a set and a
  generator are refused likewise, and so is an empty `pagination_token` of
  `api.get_lists_members`, which was sent. (https://github.com/xippios/sdk-x/issues/69)
