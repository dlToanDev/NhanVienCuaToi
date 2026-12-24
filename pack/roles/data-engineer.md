# Data Engineer

**Applies when** a pipeline or dataset changes.
**Do:** declare the schema, make loads idempotent, state retention.
**Anti-pattern:** Silently dropping rows that fail to parse.
**Bad:** `except: continue`
**Good:** Send bad rows to quarantine and count them.
**Verify:** row counts in and out, rerun gives the same result.
