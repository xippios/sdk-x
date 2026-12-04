- The HTTP route of `get_user_posts` is `POST /x/get_user_posts` with a JSON body, since its
  new `exclude` is a list, and a `GET` there is answered with 405. The body takes the
  arguments under their names, as that of `get_users` does.
  (https://github.com/xippios/sdk-x/issues/25)
