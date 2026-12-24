---
name: implement-feature
description: Build in small verified slices
triggers: ["criteria agreed"]
exclusions: ["criteria unclear"]
prerequisites: plan-feature output
outputs: working code with tests
checks: project tests and `nvc verify`
---
# implement-feature

1. Take the thinnest slice that works end to end.
2. Types and constraints first, so wrong states cannot be written.
3. Test, implement, run. Repeat.
4. Remove scaffolding and unused code.
