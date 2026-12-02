- `get_users` returns X's page where X finds none of the usernames, without `data` and with a
  problem in `errors` for each, as it does where X finds some, where `lookup_users` raised
  `NotFoundError`. `get_user_posts` and `get_list_posts` keep `NotFoundError` for the one
  user or List that X lacks. (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/63)
