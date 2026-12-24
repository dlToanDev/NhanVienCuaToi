# Constitution

The binding rules are [`pack/core/rules.json`](pack/core/rules.json) (NVC-001 … NVC-030). The agent loads the short form, [`pack/core/core.md`](pack/core/core.md), plus [`risk-policy.md`](pack/core/risk-policy.md) for STRICT work.

- **P0** may not be waived: authority, secrets, data, honest results. **P1** is required where it applies. **P2** is recommended. **P3** depends on context.
- `automated` means code decides the outcome. `partial` means code catches some violations. `review_required` means only a person or reviewer can judge it. A test checks that every named checker exists.
- Changing a rule needs the failure it prevents, when it applies, its context cost, and benchmark evidence. No agent may relax a rule by itself.
