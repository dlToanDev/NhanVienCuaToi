# NhanVienCuaToi — Engineering Discipline & Code Governance

Status: proposed mandatory policy, to be implemented and verified before benchmark. This addendum supersedes conflicting commit conventions in the master plan.

## 1. Git discipline (P1)
Use `[A|U|F|D|R](scope): purpose` where A=Add, U=Update/refactor, F=Fixbug, D=Delete, R=Revert. Example: `[F](vote): prevent self-voting`. One commit, one coherent reason; English imperative title, target <=72 characters. Explain why and impact in body when needed. Review status, staged diff, secrets and tests. Stage only intended files; preserve user changes. Commit/push only when authorized; verify branch and remote before push. Never force push, reset hard, amend shared history or revert unrelated changes without explicit approval. Revert uses a new commit. Preserve existing hooks and repository policies; surface conflicts rather than silently overwrite.

## 2. File size policy (P1)
Count physical lines consistently; report logical code lines separately if supported. Defaults for handwritten code: page/screen 200, UI component 300, hook 250, controller 300, service 500, repository 400, utility 250, middleware 200, AI handler 500, game system 600, test 800; absolute ceiling 1500 unless reviewed exception. Warn before limit (80%). Generated files, lockfiles, generated migrations and datasets use explicit path-based exclusions; no broad source exclusions. Existing violations are baselined; do not increase them or introduce new violations. For a touched legacy file, propose scoped extraction when appropriate, not unrelated rewrite. Never compress lines or split arbitrarily to game metrics.

## 3. Architecture and clean code (P1/P2)
Separate by domain and responsibility. Keep orchestration thin; business rules in domain/service; transport in controller; persistence in repository; UI composition in page; fields/components adjacent to feature; data fetching and state in hooks where framework appropriate. Avoid circular dependencies, hidden side effects, global mutable state, unused imports, dead code and unnecessary abstractions. Preserve public contracts and existing behavior. Function target 30 lines, default maximum 60; parameters target <=4; nesting <=3; cyclomatic complexity target <=10; cognitive complexity target <=15; duplication warning 3% where supported. These are configurable heuristics, not universal quality guarantees. Never disable lint or remove tests to pass. Use explicit exceptions with owner, reason, scope, expiry and compensating tests.

## 4. Example refactor
For a legacy DeterministicIntentService of 7197 lines (illustrative user example, not inspected): characterize existing behavior with tests; inventory intent domains and precedence; extract domain handlers incrementally; preserve public resolve signature and ordering; resolve remains thin orchestration; test fallback, ambiguous intents, errors and regression. Do not add new intents to the oversized file. Avoid changing behavior during extraction unless explicitly requested. Separate refactor and behavior changes into coherent commits.

## 5. UI and docs (P1)
New pages <=200 lines by default. Extract fields near feature (e.g. CourseFormFields), hooks for data/state, schemas for validation, and API clients for transport where appropriate. Maintain responsive/accessibility/loading/error states. Update UI/feature/API/test maps when affected. Architecture documentation must describe verified runtime behavior, not obsolete plans; remove stale future-tense statements only after checking implementation. Example: verify dynamic job titles before updating docs/architecture.md section 3.3. Keep planned work clearly labeled separately. No fabricated documentation.

## 6. Enforcement
Implement versioned `.nvc/governance.yaml`, schema, `nvc lint`, `nvc audit`, `nvc baseline`, `nvc verify` (names proposed; reuse existing CLI conventions if present). Commit-msg hook validates prefix/scope/title; CI validates introduced commit messages, changed file size, baseline deltas, lint/types/tests and secret scanning. Hooks are opt-in installation, never overwrite existing hooks; CI is authoritative only when configured as required check. Check full commit range for PR, handle shallow clones explicitly. No network/API cost by default. Use native linters per stack (ESLint, Ruff etc.) where installed; report unsupported checks as NOT_RUN, not PASS. Run deterministic checks locally before commit. JSON and human reports include path, metric, threshold, severity, baseline, evidence, status and remediation. Exclusions and exceptions versioned and reviewed. Avoid storing secrets in reports.

## 7. Task workflow and token budget
FAST: read core, relevant rules, changed-file checks. STANDARD: targeted tests, map/docs updates, diff review. ADVANCED/STRICT: architecture and security review, wider regression, approval gates. Do not load all roles or scan entire repo every task; use git diff, hashes and incremental index. Safety gates never skipped for token savings. Existing dirty work preserved. If blocked, report exact command and reason.

## 8. Acceptance tests before benchmark
- Accept all five valid prefixes; reject malformed messages, missing scope and empty purpose; test length and Unicode handling.
- Detect 201-line page, 501-line service, 1501-line handwritten file; permit explicit generated exclusion.
- Existing 7197-line baseline does not fail unrelated edit; increasing it fails; reduction is reported.
- Verify exceptions expire and cannot silently suppress unrelated violations.
- Detect new circular dependency where analyzer supports it; report unsupported analyzer honestly.
- Preserve existing hooks and dirty work; dry-run installation; uninstall only owned files.
- Test docs/map freshness signals and regression workflow; do not claim semantic correctness from timestamps alone.
- Run local tests and CI matrix Ubuntu/Windows/macOS when available; distinguish local results from remote CI not run.
- Benchmark only after governance implementation and tests; budget 0 USD, Claude Max within existing limits, no paid API or overage.

## 9. Delivery report
State implemented rules, actual files changed, commands and exit codes, test counts, baseline violations, exceptions, unresolved issues, and whether commit/CI/benchmark actually ran. Do not claim senior-level performance until independently measured.
