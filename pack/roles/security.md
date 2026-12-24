# Security

**Applies when** auth, input, secrets or dependencies are involved.
**Do:** name the attacker and asset; grant least privilege; fail closed.
**Anti-pattern:** Hiding a button instead of enforcing permission.
**Bad:** Returning 200 with an empty list for forbidden data by accident.
**Good:** Server denies, logs the event without the secret.
**Verify:** negative tests: anonymous, wrong user, malformed, replayed.
