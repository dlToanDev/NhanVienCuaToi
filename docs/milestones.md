# Milestones

State on 2026-12-24. `DONE` means the listed checks ran and passed on Linux, Python 3.12, Node 22.23. Nothing has been committed, pushed or released.

| Milestone | State | Evidence |
|---|---|---|
| M0 foundations | DONE locally, CI **UNVERIFIED** | schemas, ADR, threat model, research ledger; `tests/test_foundation.py`. The workflow file has never run |
| M1 core, router, context | DONE | 30 rules, 16 role cards, 14 skills; `test_router.py`, `test_context.py` |
| M2 installer, Codex adapter | DONE | `test_installer.py`; real `codex debug prompt-input` check in `test_cli.py` |
| M3 map, resolver, inspector | DONE | `test_scanner.py`, `test_resolver.py`, `tools/web-inspector/test` in real Chromium |
| M4 gates, evidence, memory | DONE | `test_gates.py`, `test_feedback.py`, `test_memory.py` |
| Vertical slice | DONE, **fix applied by the test, not by an agent** | `test_e2e.py`: install, scan, capture, Vietnamese feedback, resolve, failing gate, fix, passing gate, identical screenshots |
| M5 benchmark | harness DONE, first comparison RUN | [18 agent runs](benchmark-results.md): more tokens, better commit format only. 18 scenarios pass `nvc benchmark selfcheck`. More agent runs need the owner's approval |
| M6 release | **PARTIAL** | English and Vietnamese docs, clean wheel install checked on Linux. Open: other adapters, Windows and macOS, release |

## Independent review

A separate reviewer ran experiments against the code and reported 12 problems, among them: a migration could pass without approval when the task was already STRICT, an old pass was reported for changed code, and the resolver ignored an element the user had clicked. Each got a failing test first, then a fix. The fixes themselves have not had a second review.

## Deviations from the master plan

- `pack/profiles/` does not exist: mode limits live in `router.py`, where they are tested.
- A node keeps several `observations` instead of one viewport ([ADR 0001](adr/0001-foundations.md)).
- The pstack link in the plan is a fork; the ledger cites the original, `cursor/plugins`.
- `poteto-skills` has no licence file, so only ideas were taken.

## Next

1. Owner: review and commit, create the GitHub repository, let CI run on three systems.
2. Fewer calls per task: the [two-command change](adr/0003-two-commands.md) did not reduce total tokens in [18 runs](benchmark-results.md). The first run of the advanced suite cost 37% more than the baseline; the target is 30%.
3. Claude Code adapter, with its own integration check.
4. Inspector sessions behind a login.
