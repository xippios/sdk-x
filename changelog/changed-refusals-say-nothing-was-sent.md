- A refusal that the package makes of a call as given ends with `Nothing was sent.`, as in
  `id: '@USDA' does not match [0-9]{1,19}. Nothing was sent.`, so a caller knows that it
  spent nothing. So does the refusal of an argument by a tool's schema, as in
  `expansions.0: Input should be 'most_recent_post_id'. Nothing was sent.`, while a route's
  schema answers the detail `<argument>: <message>` alone, as before. The class of each
  refusal, `InvalidRequestError`, is unchanged.
  (sdk-core ADR-0045, https://github.com/xippios/sdk-core/issues/481,
  https://github.com/xippios/sdk-x/issues/63)
