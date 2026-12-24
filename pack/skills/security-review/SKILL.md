---
name: security-review
description: Look for ways the change can be abused
triggers: ["auth","payment","secrets","untrusted input"]
exclusions: ["cosmetic edits"]
prerequisites: the diff
outputs: findings with input and impact
checks: each finding has a failing test or a reason
---
# security-review

1. Who can call this, and what if they are someone else?
2. Try missing, oversized, repeated and out-of-order input.
3. Check logs, errors and exports for secrets and personal data.
4. Check new dependencies and widened permissions.
