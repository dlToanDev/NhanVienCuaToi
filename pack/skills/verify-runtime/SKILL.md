---
name: verify-runtime
description: Prove it in the running app
triggers: ["UI or API change"]
exclusions: ["documentation"]
prerequisites: a dev or staging environment
outputs: before and after evidence
checks: the original steps now give the expected result
---
# verify-runtime

1. Start the app locally; never use production.
2. Repeat the reported steps exactly; capture before and after.
3. Check state after a reload, and the browser console and server log.
4. If the app cannot run, report `blocked` with the reason.
