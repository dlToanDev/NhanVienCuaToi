---
name: backend-api
description: Change an endpoint safely
triggers: ["endpoint","service"]
exclusions: ["UI-only work"]
prerequisites: route and contract
outputs: endpoint with contract and integration tests
checks: success, invalid, unauthorised and repeated request
---
# backend-api

1. Find callers: `nvc map trace --id <endpoint>`.
2. Validate, authorise, then act; keep the write in one transaction.
3. Keep the response backward compatible or version it.
4. Test through HTTP, not by calling the handler.
