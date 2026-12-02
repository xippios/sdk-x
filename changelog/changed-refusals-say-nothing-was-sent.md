- A refusal that the package makes of a call as given ends with `Nothing was sent.`, as in
  `id: '@USDA' does not match [0-9]{1,19}. Nothing was sent.`, so a caller knows that it
  spent nothing. The refusals' class, `InvalidRequestError`, is unchanged.
  (sdk-core ADR-0045, https://github.com/xippios/sdk-core/issues/481,
  https://github.com/xippios/sdk-x/issues/63)
