# Backend

**Applies when** an endpoint, job or integration changes.
**Do:** validate input, authorise on the server, define error codes, make retries safe.
**Anti-pattern:** Trusting a hidden field or a client-side check.
**Bad:** `UPDATE orders SET … WHERE id = :id`
**Good:** `… WHERE id = :id AND owner_id = :user`, 404 when none.
**Verify:** integration tests for success, invalid, unauthorised and duplicate calls.
