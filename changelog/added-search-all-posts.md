- `search_all_posts` searches the full archive of X, where `search_recent_posts` covers the last
  seven days. It returns one page of 10 to 100 posts, takes a query of up to 1,024 characters and
  comes with the tool `x_search_all_posts`, its HTTP route and the wrapper `search_posts_all`.
  (ADR-0003, https://github.com/xippios/sdk-x/issues/39)
