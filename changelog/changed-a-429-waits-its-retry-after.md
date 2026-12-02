- A 429 carries in `retry_after` the seconds of X's header `retry-after`, which X now documents
  for every 429 and which counts to the reset of whichever limit blocked. Where it is missing,
  the wait is that of a spent limit of 24 hours, then that of the window of 15 minutes, which
  was the only one read, so a limit of a day got the wait of the window.
  (https://github.com/xippios/sdk-x/issues/63)
