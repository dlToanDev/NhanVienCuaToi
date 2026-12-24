---
brief: reproduce, write a failing regression test, find the cause, fix minimally, run the surrounding suite
---
# Workflow: bugfix

1. State expected and actual.
2. Reproduce; keep the failing output.
3. Write a failing regression test when feasible.
4. Find the cause; explain it in one sentence.
5. Fix minimally.
6. Same reproduction and test now pass; run the surrounding suite.
7. `nvc verify`, then report.
