# Working on this repository

- Product code: `src/nhanviencuatoi`. Guidance shipped to users: `pack/`. Contracts: `schemas/`.
- Checks: `.venv/bin/ruff check .`, `.venv/bin/mypy`, `.venv/bin/pytest`, and `npm test` in `tools/web-inspector`.
- Write a failing test first. Statuses come from exit codes; never add a path that turns blocked or unverified into passed.
- `pack/` text costs tokens in every user task: shorten before adding.
- Do not edit `benchmarks/` to make a run pass.
- Commits: `[A|U|F|D|R](scope): purpose`, one reason, only when asked. Run `.venv/bin/nvc lint` before committing.
- Never push, publish or start paid agent runs without the owner's approval.
