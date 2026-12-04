- `scripts/record_fixture.py` records users by id, the Lists that a user owns or follows and the
  credit balance, for the three accounts' ids alone, and counts a List at 0.005 USD. It rewrites
  every List's `name` beside its `description`, and writes the balance's figures and each grant's
  amount as invented figures that keep the document's sums. Its step hands core each figure that
  it replaced, so that core refuses a write that keeps one as X sent it.
  (https://github.com/xippios/sdk-x/issues/26, https://github.com/xippios/sdk-x/issues/27,
  https://github.com/xippios/sdk-x/issues/97)
