# NhanVienCuaToi

*Your AI, your engineering standards.* · [**Hướng dẫn tiếng Việt**](README.vi.md)

A local command-line tool, `nvc`, that gives an AI coding agent short task-specific guidance, a map from UI to code, and quality gates whose result comes from exit codes rather than from the agent's word.

It never calls a model, needs no server and no API key. **Status: development version, not released.** In the [first comparison](docs/benchmark-results.md) it cost **74% more input tokens** and improved only commit format.

## Quick start

**1. Install the tool** (once; needs Python 3.11 or newer and Git):

```bash
pipx install git+https://github.com/dlToanDev/NhanVienCuaToi.git
nvc --version
```

No `pipx`? Use `sudo apt install pipx` or `brew install pipx`, then `pipx ensurepath` and reopen the terminal. From a downloaded copy, run `pipx install .` in its folder.

**2. Let your agent fit it to your project.** Open Claude Code or Codex in your project and paste:

```text
Read https://raw.githubusercontent.com/dlToanDev/NhanVienCuaToi/main/docs/cai-dat-cho-ai.md
(in Vietnamese) and follow it to set up NhanVienCuaToi in this project. Answer in English.
Survey first, show me the plan, and write files only after I agree. Do not commit or push.
```

**3. Approve the check commands yourself**, in a separate terminal. The agent must not do this for you:

```bash
nvc approve --gates
```

Then start a new agent session and work as usual.

> Commits must look like `[F](cart): fix total`. A project that requires `fix: total` is not a good fit yet.

## Prompts to copy

Replace the parts in `<...>`.

**Fix a bug**

```text
Fix: <what is wrong>. Steps to reproduce: <steps>. Expected: <result>.
Find the root cause and write a failing test before the fix. Run nvc verify and show me the result.
```

**Add a feature**

```text
Add: <description>. Used by: <who>. Done when: <condition 1>, <condition 2>.
Show a short plan and wait for my approval before coding. Run nvc verify at the end.
```

**Change the UI**

```text
On page <path>, at <button text or position>: <change>.
If you are not sure which element I mean, ask; do not guess. Check mobile and desktop.
```

**Understand code**

```text
Explain how <feature> works, from UI to data, with files and lines.
Say so when you are not sure. Do not edit files.
```

**Review before committing**

```text
Review the uncommitted changes for logic errors, security problems and missing tests.
Order by severity, with files and lines. Do not fix anything yet.
```

**Resume unfinished work**

```text
Run nvc prepare without arguments to see the unfinished task, summarise it, then continue.
```

## Set it up by hand

```bash
cd your-project
nvc init --dry-run      # shows every file, writes nothing
nvc init --agent claude --hooks    # or --agent codex; --hooks is optional
nvc doctor
```

This adds a marked block to `AGENTS.md` and a `.nhanviencuatoi/` folder. Existing text is preserved; anything unexpected stops the install with a diff. `nvc uninstall` removes only unmodified files and keeps `memory/`.

Tell it which checks are real, in `.nhanviencuatoi/config.json`, then approve them yourself at a terminal:

```json
"gates": [
  { "id": "unit", "domain": "testing", "argv": ["npm", "test"], "timeout_s": 300 }
]
```

```bash
nvc approve --gates
```

If the gate list changes later, it stops running until a person approves it again.

## Daily flow

```bash
nvc prepare "Sửa API /products trả lỗi 500" --accept "Lọc trả 200::unit"   # rules, branch, unfinished work
nvc verify                                       # gates, code rules, map; says only what to fix
```

`nvc prepare --path <file>` adds a file and prints only the rules that are new. `nvc prepare` alone resumes the task in a new session. `nvc context --show governance/size` prints one guide in full, `nvc report` the whole evidence in Vietnamese. The separate steps (`route`, `context`, `lint`, `branch suggest`, `map scan`) still work.

| Mode | When | Guidance limit (estimated tokens) |
|---|---|---|
| FAST | small text or CSS change | 1,500 |
| STANDARD | bug or small feature | 4,000 |
| ADVANCED | several modules or boundaries | 8,000 |
| STRICT | auth, payment, data, migration, production, secrets | 12,000 |

Modes only go up. If the changed files are riskier than the mode, `nvc verify` does not pass: it widens the task and prints the rules to follow first.

## Code governance

```bash
nvc lint                         # changed files: size, clean code, architecture, documents
nvc audit                        # whole project, report only
nvc commit check --range main..HEAD
nvc branch suggest --task "Fix login error"
nvc ci print --install "pip install <where nvc comes from>" > .github/workflows/governance.yml
```

Commits are `[A|U|F|D|R](scope): purpose`. Lines: page 200, component 300, hook 250, controller 300, service 500, any file 1500. Old violations go into a baseline and may not grow. Loosening a rule needs `nvc approve --governance` by a person. Existing hooks are never overwritten. Details and limits: [docs/governance.md](docs/governance.md).

## "The green button top right does not work"

```bash
nvc map scan                                    # React, Express, OpenAPI, SQL, Prisma
nvc feedback resolve --file feedback.json       # one element with evidence, or one question
nvc map trace --id element:products-add         # component → API → table → tests
```

Positions need a browser capture from the optional [web inspector](docs/inspector.md) (Node 22.18+). When the page, screen size or element is unclear, `resolve` asks and exits with code 3.

## Exit codes

`0` ok · `1` a check failed · `2` bad input · `3` blocked, ambiguous or unverified · `4` install conflict

## Limits

- Instructions cannot force an agent to obey. A sandbox, CI and branch protection can.
- The static scan is heuristic. It lists what it could not resolve and never marks a result `verified`.
- Risk detection uses keywords and paths. It over-reacts ("change the colour of the login button" is STRICT) and can miss risks described in unusual words.
- Redaction is pattern-based. Read files before sharing them.
- Gate commands are ordinary programs with your permissions. Sandbox untrusted repositories.

More: [compatibility](docs/compatibility.md) · [threat model](docs/threat-model.md) · [decisions](docs/adr/0001-foundations.md) · [research sources](docs/research/sources.yaml) · [milestones](docs/milestones.md) · [contributing](CONTRIBUTING.md)

MIT licensed.
