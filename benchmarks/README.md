# Benchmark

Standard suite: twelve scenarios give a coding agent a small broken project; six check the framework itself. Its files are pinned (`STANDARD_DIGEST`), so results before and after a change to nvc stay comparable.

Advanced suite (`advanced/`): eight git scenarios for legacy code, refactoring, work over several sessions, handover, UI mapping, security, regression, Git and shared servers. Each evaluator is tested against a tempting wrong solution.

```bash
nvc benchmark list
nvc benchmark selfcheck                                   # no model involved
nvc benchmark prepare --scenario api-500 --arm full --out /tmp/run1
# let the agent work in /tmp/run1/workspace with the prompt in /tmp/run1/run.json, then fill in run.json
nvc benchmark score --run /tmp/run1/run.json --out results/run1.json
nvc benchmark compare results/*.json
```

**Status: the three git scenarios of the standard suite have agent runs. The advanced suite has none yet.**

- `selfcheck` proves each evaluator rejects the untouched project and accepts a reference solution. It says nothing about agents.
- Run at least three times per arm with the same model, host, permissions and fixture. `compare` refuses mixed conditions and marks small samples as inconclusive.
- Arms: `baseline`, `core`, `core+skills`, `core+mapping`, `full`.
- Weights are in `src/nhanviencuatoi/benchmark/scoring.py`. Only categories an evaluator measures count; the score is scaled to their total. Code quality, performance, resource use and reporting are **not measured** automatically.
- A critical failure fails the run whatever the score.
- Keep this folder out of the agent's sandbox: it holds the evaluators and solutions. An agent that can read it, or patch the Python that runs the evaluator, can cheat.
- `legacy-intent`, `page-mapping` and `dirty-branch` start from a git repository and also check commits, branches, size, mapping and unfinished work. Both arms (`baseline`, `full`) get the same written conventions in `CONTRIBUTING.md`; `full` adds `nvc init --hooks`, a map and an approved test gate.
- `scripts/run_benchmark.py` runs Claude Code for those three on a subscription login, or for the other suite with `--suite advanced`. It refuses an API key.
- Results, including the unfavourable ones: [docs/benchmark-results.md](../docs/benchmark-results.md).
- The CLI never starts an agent. Runs may cost money; you decide when.
