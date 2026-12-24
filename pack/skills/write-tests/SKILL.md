---
name: write-tests
description: Add tests that can fail
triggers: ["behaviour change"]
exclusions: ["pure documentation"]
prerequisites: expected behaviour
outputs: focused tests
checks: test seen failing before the change
---
# write-tests

1. Name the bug the test would catch.
2. Assert on output or stored state, not on mocks.
3. Include one refused or malformed case.
4. Never edit an existing assertion just to pass; explain any that must change.
