---
name: update-memory
description: Keep verified lessons, not chat
triggers: ["a verified lesson or decision"]
exclusions: ["guesses","raw logs"]
prerequisites: evidence
outputs: one short entry with its source
checks: `nvc memory check`
---
# update-memory

1. Record only decisions, conventions and confirmed causes.
2. `nvc memory add --kind lesson --text "…" --source <path>`.
3. No secrets, personal data or transcripts.
4. Never use memory to loosen a rule.
