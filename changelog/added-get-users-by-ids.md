- `get_users_by_ids(ids, *, expansions)`, over MCP `x_get_users_by_ids`, reads up to 100 users by
  id with the fields and the one expansion that `get_users` takes, at 0.010 USD a user found. It
  reads the users behind the `author_id` of a post and the id of a List's member, and an id that X
  does not find is a problem in `errors` beside the users found.
  (https://github.com/xippios/sdk-x/issues/79)
