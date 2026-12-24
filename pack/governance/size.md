---
brief: extract by responsibility into a new module when a file is near its limit; an old oversized file may not grow; no compressed lines
---
# Governance: size

- Check the space left before adding. At 80% plan the split; at the limit extract first.
- Extract by responsibility: page → component → hook → service. Never compress lines or split at random.
- An old oversized file may shrink or stay, not grow. Put new logic in a new module; no unrelated rewrite.
- Generated files: exact path in `governance.json`, with a reason. Limits and exceptions are a person's decision.
