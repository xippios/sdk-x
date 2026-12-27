- `get_list` returns one List by its id, with its name, description, creation time and counts, and
  raises `NotFoundError` with X's words for a List that X does not have. It comes with the tool
  `x_get_list`, its HTTP route and the wrapper `get_lists_by_id`.
  (ADR-0002, https://github.com/xippios/sdk-x/issues/40)
