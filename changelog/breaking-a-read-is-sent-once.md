- A call sends its request once, since X bills a read. A 429, a 5xx and a failed connection
  reach the caller at once, the 429 with the seconds to wait in `retry_after`, where the client
  sent the request up to four times and waited out a 429 of up to 30 s.
  (sdk-core ADR-0061, https://github.com/xippios/sdk-x/issues/63)
