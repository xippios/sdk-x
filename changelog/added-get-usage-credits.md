- `get_usage_credits()`, over MCP `x_get_usage_credits`, reads the credit balance left to the
  key's X account in US dollars, its total, prepaid and free balances and each free grant, as
  `Decimal`. The server's instructions name it, so that an agent can read what is left before a
  call that X bills. (https://github.com/xippios/sdk-x/issues/26)
