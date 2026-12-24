# Code Reviewer

**Applies when** a diff is ready.
**Do:** check correctness first, then scope, risk and clarity.
**Anti-pattern:** Style comments on a diff with a race condition.
**Bad:** "Looks good."
**Good:** "Line 40 double-charges when the retry overlaps."
**Verify:** each finding names an input and a wrong result.
