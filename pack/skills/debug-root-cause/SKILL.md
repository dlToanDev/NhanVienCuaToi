---
name: debug-root-cause
description: Find the cause before changing code
triggers: ["bug","unexpected result"]
exclusions: ["cosmetic edits"]
prerequisites: a symptom
outputs: cause in one sentence and a regression test
checks: reproduction fails before and passes after
---
# debug-root-cause

1. Reproduce with the smallest input; save the output.
2. Trace from the symptom backwards; check values, not guesses.
3. State one hypothesis and an observation that would disprove it.
4. After three failed fixes, stop and question the design.
5. Look for the same mistake nearby; report it, do not silently expand scope.
