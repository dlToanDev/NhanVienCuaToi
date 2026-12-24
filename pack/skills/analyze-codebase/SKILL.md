---
name: analyze-codebase
description: Map how an area works before changing it
triggers: ["understand","large change"]
exclusions: ["single-line edits"]
prerequisites: read access
outputs: a short map of entry points, data flow and risks
checks: every claim cites a file
---
# analyze-codebase

1. Run the existing tests first; note failures that predate you.
2. `nvc map scan`, then `nvc map trace --id <node>` instead of reading whole folders.
3. Follow one real request from entry to storage.
4. Write entry points, invariants, risky spots and unknowns, each with a path.
