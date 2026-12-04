- `get_list_members(id, *, max_results, pagination_token)`, over MCP `x_get_list_members`, reads
  one page of a List's members, counted at 0.010 USD a member as a user. The page holds 10 members
  by default, where X's own default is 100, since X bills each member returned, and a member comes
  without `url`, since a List's members are other accounts. A List that X does not have returns
  X's page as sent, with no `NotFoundError` as `get_list_posts` raises.
  (ADR-0001, https://github.com/xippios/sdk-x/issues/23)
