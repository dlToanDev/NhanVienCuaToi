# Compatibility

Only combinations that were actually run are marked verified. Checked 2026-12-24.

| Agent | Status | Evidence |
|---|---|---|
| Codex CLI 0.167.0 | entry file loading **verified** | `tests/test_cli.py::test_codex_really_loads_the_managed_block` renders the prompt with `codex debug prompt-input`, without calling a model |
| Claude Code 2.1.358 | entry file loading **verified** with a real call | `tests/test_cli.py::test_claude_really_loads_the_managed_block` (opt-in: `NVC_CLAUDE_CHECK=1`, uses plan quota) |
| Codex following the workflow by itself | **untested** | needs model runs |
| Cursor, Copilot, Gemini, Antigravity | **not provided** | no adapter ships until its integration check exists. You can point the tool at `AGENTS.md` by hand |

| Platform | Status |
|---|---|
| Linux, Python 3.12, Node 22.23 | **verified** locally |
| Linux, macOS, Windows, Python 3.11 and 3.13 | **unverified**; the CI matrix is written but has never run |

Claude Code reads `AGENTS.md` only when no `CLAUDE.md` exists in the project or above it ([documentation](https://code.claude.com/docs/en/memory#agents-md)). `nvc init --agent claude` therefore writes to `AGENTS.md`, or to `CLAUDE.md` when one is already in effect. With `AGENTS.md`, Codex and Claude Code share the same block. Claude Code ignores instruction files inside its own session scratchpad folders.

Codex reads at most one instruction file per directory: an `AGENTS.override.md` hides `AGENTS.md` ([documentation](https://developers.openai.com/codex/guides/agents-md)). `nvc doctor` warns about it.
