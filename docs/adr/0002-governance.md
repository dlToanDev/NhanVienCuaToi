# ADR 0002: governance

Accepted 2026-12-24.

- **Policy lives in `.nhanviencuatoi/governance.json`**, not `.nvc/governance.yaml` as proposed: one project folder, one format, no YAML dependency.
- **Built-in analysis covers what the standard library can do well**: line counts for every language, a syntax tree for Python, a lexer for TypeScript imports. Everything else goes through the project's own linter (Ruff, ESLint and Oxlint output is understood) or is reported as `NOT_RUN`.
- **Debt is a ratchet compared with the previous revision.** A local file alone would let an agent accept its own violations, so any weakening needs an approval stored outside the project.
- **Lines are physical lines.** Packing statements on one line is its own violation.
- **Hooks are opt-in and never chained automatically.** If any hook exists, nothing is installed and the command to add is printed.
- **The staged check skips native linters**, because they read the working tree and not the index. `nvc lint`, `nvc verify` and CI run them.
- **Function metrics beyond length are warnings**: they are heuristics, and a project can promote them to errors.
