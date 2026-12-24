# Contributing

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
(cd examples/shop && npm ci) && (cd tools/web-inspector && npm ci && npx playwright install chromium)
.venv/bin/ruff check . && .venv/bin/mypy
NVC_REQUIRE_E2E=1 .venv/bin/pytest
(cd tools/web-inspector && npm run typecheck && npm test)
```

- Commits: `[A|U|F|D|R](scope): purpose`, one reason each. Run `nvc lint` first; this repository follows its own [governance](docs/governance.md).
- Write the failing test first. Do not weaken a test to pass.
- A new rule states the failure it prevents, when it applies, its context cost and how it is checked. Mark it `automated` or `partial` only when the checker exists.
- A new adapter needs official documentation and an integration test.
- Changing a benchmark file needs `python scripts/update_benchmark_manifest.py` and makes older results incomparable.
- Record sources, licences and commits in `docs/research/sources.yaml`.
