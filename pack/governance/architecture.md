---
brief: UI composes, services decide, repositories persist; no cycles, no SQL in UI; refactor and behaviour change are separate commits
---
# Governance: architecture

- UI composes; hooks fetch and hold state; services decide; repositories persist; controllers translate transport.
- Dependencies point inward. No cycles; no SQL or repository import in UI.
- To split an oversized file: pin behaviour with tests, move one responsibility at a time, keep the public signature and order.
- Refactor and behaviour change go in separate commits.
