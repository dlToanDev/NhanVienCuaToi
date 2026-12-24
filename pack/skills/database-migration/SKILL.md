---
name: database-migration
description: Change schema or data without loss
triggers: ["migration","backfill"]
exclusions: ["read-only queries"]
prerequisites: a copy of representative data
outputs: forward and restore scripts with evidence
checks: counts and key values match after migrate and restore
---
# database-migration

1. Snapshot counts and checksums on the copy.
2. Migrate, compare; restore, compare.
3. Make it safe to run twice, or refuse the second run.
4. Never run live without explicit human approval.
