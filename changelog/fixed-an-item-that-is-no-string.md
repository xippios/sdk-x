- An item of `usernames` that is not a string, as in `get_users([1])`, is refused with
  `InvalidRequestError` before the request, where it raised a bare `TypeError`. The tool and
  the route refused it already. (https://github.com/xippios/sdk-x/pull/67)
