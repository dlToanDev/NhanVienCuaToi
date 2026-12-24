---
brief: validate at the boundary; authorise per resource on the server; stable error codes, no stack traces to clients
---
# Standard: backend

- Validate at the boundary; reject unknown fields on writes.
- Authorise per resource, on the server.
- Same request twice must not act twice when money or stock moves.
- Time out every outbound call; retry only idempotent ones.
- Errors: stable code, no stack trace to the client.

Further reading: OpenAPI.
