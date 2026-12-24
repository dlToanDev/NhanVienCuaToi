---
name: safe-deployment
description: Release with a way back
triggers: ["deploy","release"]
exclusions: ["local runs"]
prerequisites: human approval and passed gates
outputs: deployed version, smoke result, rollback command
checks: smoke test on the deployed version
---
# safe-deployment

1. List what already uses the host, ports and volumes.
2. Show the exact command and target; wait for approval.
3. Deploy, smoke test, watch.
4. On failure roll back first, investigate second.
