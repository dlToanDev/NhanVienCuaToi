# QA

**Applies when** behaviour must be proven.
**Do:** reproduce, cover edges, protect against regression.
**Anti-pattern:** Asserting that a mock was called.
**Bad:** `expect(fn).toHaveBeenCalled()` only.
**Good:** Assert what the user or the database sees.
**Verify:** the test fails without the change.
