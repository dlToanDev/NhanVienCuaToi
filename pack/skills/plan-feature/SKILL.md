---
name: plan-feature
description: Agree what done means before building
triggers: ["new behaviour"]
exclusions: ["bug fixes"]
prerequisites: request
outputs: criteria, approach, out-of-scope list
checks: every criterion has a check
---
# plan-feature

1. List criteria as observable results, with one failure case.
2. Find the closest existing feature and copy its shape.
3. Name data changes, contract changes and the riskiest assumption; test that assumption first.
4. Ask only what changes the criteria.
