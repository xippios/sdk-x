- The wait of a spent rate limit is tested on X's own 429. After 30 calls of `get_usage_credits` in
  15 minutes X refuses the next one, and `RateLimitError.retry_after` is X's `retry-after`, the
  seconds until the window resets. `scripts/reach_rate_limit.py` uses up that limit, 30 requests at
  most, and `scripts/record_fixture.py` writes a case named `rate_limited` from a 429 alone.
  (https://github.com/xippios/sdk-x/issues/80)
