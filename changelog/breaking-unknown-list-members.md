- `get_list_members` raises `NotFoundError` with X's words for a List that X does not have, as
  `get_list_posts` does, where it returned X's page with the problem in `errors`. Over MCP
  `x_get_list_members` answers with the error's text, and its HTTP route with a 404.
  (ADR-0002, https://github.com/xippios/sdk-x/issues/89)
