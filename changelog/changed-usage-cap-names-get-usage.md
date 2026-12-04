- The error of a spent usage cap names `get_usage`, over MCP `x_get_usage`, which gives the day
  of the month on which the next billing cycle starts as `cap_reset_day`. `retry_after` stays 31
  days, the longest cycle, since X's refusal names no day.
  (https://github.com/xippios/sdk-x/issues/44)
