- The MCP server's instructions are the package's own: each answer with data spends X credits,
  `x_get_users` gives the user ids that `x_get_user_posts` takes, and a page goes on with the
  `next_token` of the page before. They named `x_list_*` tools, which this server has not, and
  the description of `x_get_users` now names the tool that takes its ids.
  (https://github.com/xippios/sdk-x/issues/29)
