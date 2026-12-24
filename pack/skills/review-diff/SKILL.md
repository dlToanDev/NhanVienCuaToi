---
name: review-diff
description: Read your own diff as a stranger
triggers: ["before reporting"]
exclusions: []
prerequisites: a diff
outputs: list of problems, or none
checks: `git diff` read in full
---
# review-diff

1. Does each hunk serve the request? Remove the rest.
2. Look for changed behaviour nobody asked for, leftover debug code, weakened tests.
3. Check error paths and concurrency.
4. In STRICT, ask for an independent review when the host supports one.
