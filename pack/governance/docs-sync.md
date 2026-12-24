---
brief: structure changed: update the architecture document in the same commit; if `.nhanviencuatoi/maps/features.json` exists, add a new page or feature to it
---
# Governance: documents

- Structure changed? Update the architecture document in the same commit, from what the code does now, not from the plan.
- `nvc map scan` after adding or deleting code files. New page or feature: add it to `.nhanviencuatoi/maps/features.json` with docs and tests.
- Memory flagged stale: check it, then `nvc memory add` it again or delete the line.
- Nothing to document: say so in the commit, `Docs: none - <reason>`.
