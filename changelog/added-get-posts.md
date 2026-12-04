- `get_posts(ids)`, over MCP `x_get_posts`, reads up to 100 posts by id with the fields that the
  other post tasks ask for, at 0.005 USD a post returned. An id that X does not find is a problem
  in `errors` beside the posts found. (https://github.com/xippios/sdk-x/issues/21)
