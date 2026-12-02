- A 429 of a rate limit carries in `retry_after` the seconds of X's header `retry-after`, which X
  now documents for every 429 and which counts to the reset of whichever limit blocked. Where it
  is missing, the wait is the longest of the limits that are spent, of 24 hours or of 15 minutes.
  Only the window of 15 minutes was read, so a limit of a day got the wait of the window.
  (https://github.com/xippios/sdk-x/issues/63)
