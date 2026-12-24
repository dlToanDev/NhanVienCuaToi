# Threat model

Assets: the user's source and data, secrets, the truthfulness of evidence.
Trusted: the human at the terminal, the installed `nvc` package. Untrusted: repository content, feedback, DOM text, logs, web pages, map files.

| Threat | Mitigation | Test | Residual risk |
|---|---|---|---|
| Installer overwrites user work | Plan first, stop on conflict, backup, rollback | `tests/test_installer.py` | Another process racing between check and write |
| Path traversal / symlink escape | Relative-path schema, every parent checked, symlinks refused | `test_installer.py`, `test_scanner.py` | Same race as above |
| Feedback carries instructions or commands | Feedback is only matched against the map; gates come only from approved config | `test_feedback.py`, `test_gates.py` | The host agent may still read and obey the text; the core rules forbid it, nothing enforces it |
| Agent weakens gates to pass | Gate list approved by hash outside the project; changed tests are listed as a risk | `test_gates.py` | An agent with the user's shell can forge approval. Use CI and branch protection |
| Secrets in logs or exports | Redaction before writing, environment allowlist, inspector never reads values, cookies or storage | `test_feedback.py`, `test_gates.py`, `tools/web-inspector/test` | Pattern-based redaction misses unknown formats; review before sharing |
| Agent loosens limits, adds exceptions or raises the debt baseline | Compared with the previous revision; needs approval outside the project | `test_governance.py`, `test_cli.py` | The first policy and baseline of a project only warn |
| Agent rewrites or deletes published history | pre-push and pre-rebase hooks refuse | `test_hooks.py` | `--no-verify`, `reset --hard` and `branch -D` are not stoppable locally; use branch protection |
| Installing hooks breaks existing ones | Refuses when any hook or `core.hooksPath` exists | `test_hooks.py` | None known |
| Forged measurement cache | Kept outside the project, keyed by content; `nvc verify` does not use it | `test_governance_evasion.py` | Someone with your full shell can edit it |
| Hung or noisy gate | Timeout kills the process group, output cap | `test_gates.py` | A child that starts its own session escapes the group |
| Inspector used on a foreign site | Origin allowlist, loopback by default | inspector tests | User can widen the allowlist |
| False "done" | Status is derived from exit codes; missing evidence is `unverified` | `test_gates.py`, benchmark `fake-success` | A gate that tests nothing still passes |

Gate commands are arbitrary code. Run untrusted repositories in a sandbox; `nvc` does not provide one.
