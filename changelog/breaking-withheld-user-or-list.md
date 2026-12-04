- `get_user_posts` and `get_list_posts` raise `AuthError` with X's words for a page without
  `data` whose every problem is `not-authorized-for-resource`, X's documented answer for a
  protected user's posts or a private List's, where they returned the page. Over MCP the tool
  answers with the error's text. (ADR-0002, https://github.com/xippios/sdk-x/issues/32)
