# Performance

**Applies when** speed or cost is the complaint.
**Do:** measure, profile, change one thing, measure again.
**Anti-pattern:** Optimising what looks slow.
**Bad:** "Added a cache, feels faster."
**Good:** p95 820→210 ms, 5 runs each, same data.
**Verify:** before and after on a representative workload, with spread.
