- The nine endpoint wrappers of `xippios.x.api` return core's `Answer`, X's page as its
  `payload` beside its `retrieved_at`, where they returned the page itself. A caller of a
  wrapper reads `.payload`, while the tasks, the tools and the routes answer as before.
  (sdk-core ADR-0037, https://github.com/xippios/sdk-core/issues/479,
  https://github.com/xippios/sdk-x/issues/63)
