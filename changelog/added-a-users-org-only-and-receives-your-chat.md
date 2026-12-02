- A user has the fields `org_only` and `receives_your_chat`, and `UserField` the two values that
  ask for them, as version 2.175 of X's OpenAPI document has them. The wrappers of `xippios.x.api`
  take them in `user_fields`, while the tasks ask for the fields they asked for before.
  (https://github.com/xippios/sdk-x/issues/54, https://github.com/xippios/sdk-x/issues/63)
