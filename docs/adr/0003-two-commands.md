# ADR 0003: two commands, fewer tokens

Accepted 2026-12-24. Numbers come from the 18 runs in [benchmark results](../benchmark-results.md).

## Where the tokens went

The host sends the whole conversation again with every call, so a text costs its size times the calls that follow.

| Measured, mean per run | baseline | full |
|---|---|---|
| Calls to the model | 8.3 | 11.0 |
| Context at the first call | 18,440 | 19,673 |
| Context added during the run | 10,334 | 19,521 |

- Installed instructions: 1,233 tokens in every call.
- Agents made 3 to 8 shell calls with nvc in them. Those returned 10,700 to 34,000 characters, project files read in the same call included.
- Read twice: the core rules (1,711 characters per run) are in `AGENTS.md` and came again from `nvc context`.
- Little use: role cards (about 1,600 characters per run), and the task as JSON, which `nvc route` prints without `--out`.
- Late rework: agents scanned the map again after adding a test file.

Not measured: tokens per category. The transcripts hold characters, and one shell call often mixes nvc output with project files.

## Decisions

- **`nvc prepare` starts, widens and resumes a task; `nvc verify` ends it.** They reuse the router, lint, branch, map and gate code. The separate commands stay.
- **One line per rule, the full text on demand** (`nvc context --show`). Risk rules are always printed in full, but only for the risks of this task. Role cards are no longer printed.
- **Nothing is printed twice.** The core rules stay in `AGENTS.md` only. `--path` prints the difference.
- **Programs say what programs know**: room left, old debt, unfinished files, commits so far, stale memory. The feature map and the commit check are mentioned only when they apply.
- **Staleness is checked, not assumed.** Lessons whose source changed are left out; the map is scanned again when code files came or went.
- **`nvc verify` never accepts a new risk by itself.** That run stays blocked; the task grows and its new rules are printed.
- **Hooks and `nvc verify` name each new warning.** A first version printed only their number, and agents ran more commands to find out what it meant.
- **Estimates use 2.3 bytes per token**, measured on the installed block. The former 4 reported about 40% too little.

- **The commit hook updates the map**, so one `nvc verify` serves a task with several commits. The hook changes the index only when a stale map is the single problem. In nine runs agents called `nvc verify` less than half as often; a saving in tokens is [not proven](../benchmark-results.md).

- **The token target is relative: at most 30% more input tokens than the baseline of the same runs.** It replaces 220,000, which was about what the baseline alone needs. `scripts/run_benchmark.py` prints whether it was met. Last measured: +65% on the standard suite and +37% on the advanced one, so it is not met.
- **A title that names a feature and a fix is refused at commit time.** Of 27 runs with nvc, the one truly mixed commit had a clean title, so this would not have caught it; guessing from the content would refuse valid commits.

## Ideas from Noodle, proposed only

[Noodle](https://github.com/poteto/noodle) (MIT, v0.1.5) schedules agents. Its documentation has no measurement of tokens or quality, so benefits here are expectations. Its author does not endorse this project.

| Topic | What it does | Proposal |
|---|---|---|
| Skills | a folder with `SKILL.md`; the first match on a path list wins | project folder before the pack, so a team can replace a guide without a conflict on update |
| Context | the preamble tells agents not to read its state files | adopted: `AGENTS.md` says so |
| Worktree | merge under a lock; cleanup refuses unmerged work | a read-only check for unmerged or unsaved work, if parallel work is ever added |
| Approval | `auto`, `supervised`, `manual` | a project setting for which steps need a person, never below today's rules |
| Scheduler | a full snapshot goes to a scheduling agent each cycle | no: costs tokens and needs an orchestrator |
| Runtime | starts Claude or Codex; its example skips permission prompts | no: against our security rules |
| Brain | notes agents read before work, without a documented size limit | no: memory here stays short and tied to a source |
