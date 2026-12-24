# ADR 0001 — Foundations

Status: accepted · 2026-12-24

| Decision | Why | Cost if wrong |
|---|---|---|
| Python ≥3.11, argparse, one runtime dependency (`jsonschema`) | Every persisted file is schema-checked at the boundary; hand-written validators drift | jsonschema pulls a compiled wheel (`rpds-py`); unusual platforms may need a compiler |
| The CLI never calls a model | Local-first, no cost, no key; the host agent reasons | Routing is keyword-based and coarser than a model |
| Mode can only rise; any risk signal means STRICT, even for "change the colour of the login button" | A false STRICT costs tokens, a false FAST costs data | Over-escalation on wording; reasons are printed so a human can see why |
| One graph file, nodes hold many `observations` | The spec example has one viewport per node, but the same button needs desktop and mobile bounds without duplicating identity | Slightly larger nodes than the spec example |
| Static scanner is a tolerant lexer, not a TypeScript parser | No Node requirement for the CLI | Misses exotic syntax; whatever it recognises but cannot resolve goes to `unresolved` |
| Gate commands need approval by hash, stored outside the project | An agent that edits the gate list invalidates the approval | An agent with full shell access as the same user can still forge it: sandbox and CI are the real boundary |
| Token counts are estimates (`utf8_bytes/4`) and labelled so | No tokenizer matches every host model | Budgets are approximate |

Exit codes: `0` ok · `1` check failed · `2` bad usage or invalid input · `3` blocked, ambiguous or unverified · `4` install conflict.
