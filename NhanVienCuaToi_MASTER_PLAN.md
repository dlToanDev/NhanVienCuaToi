# NhanVienCuaToi — Master Plan v1.0

**Tên repository đề xuất:** `DLToanDev/nhanviencuatoi`  
**Slogan:** Your AI, your engineering standards.  
**Trạng thái:** Đặc tả triển khai, chưa phải sản phẩm đã kiểm thử.  
**Ngôn ngữ:** tài liệu người dùng tiếng Việt và tiếng Anh; rule/schema/code ưu tiên tiếng Anh.  
**License đề xuất:** MIT, sau khi kiểm tra nguồn và quyền sử dụng.

## 1. Tầm nhìn và phạm vi

Xây dựng framework local-first, model-agnostic để AI coding agent làm việc có kỷ luật như một kỹ sư fullstack giàu kinh nghiệm. Người dùng giao yêu cầu bằng ngôn ngữ tự nhiên; agent hiểu dự án, chọn chuyên môn, thực hiện, kiểm chứng và báo cáo. Không huấn luyện model mới, không cần VPS, không bắt buộc API key riêng, không mặc định chạy 16 agent. Framework không bảo đảm năng lực Senior: phải đo bằng benchmark. Không tự động deploy production, không thay đổi dịch vụ ngoài phạm vi.

MVP: CLI cài đặt an toàn, hướng dẫn ngắn, router, skills chọn lọc, project map cho web, feedback resolver, quality gates và benchmark tái lập. Game engine, mobile, đa agent, dashboard và semantic indexing là mở rộng sau MVP.

## 2. Nghiên cứu và nguyên tắc thiết kế

| Nguồn | Áp dụng | Không sao chép máy móc |
|---|---|---|
| [pstack guide](https://github.com/lgs/lauren-plugins/blob/main/pstack/docs/guide/README.md) | Router chọn playbook, điều tra trước sửa, xác minh trên ứng dụng thật | Không bắt buộc nhiều model hoặc toàn bộ playbook |
| [Lauren Tan — All Code Is Slop (Except Mine)](https://www.youtube.com/watch?v=O_zcc6Xl12g) | Kiến trúc, lint, runtime verification, feature map | Formal verification chỉ khi rủi ro và bài toán phù hợp |
| [poteto-skills](https://github.com/DipsySu/poteto-skills) | Chuyển quy định thành cơ chế kiểm tra được | Đây là nguồn cộng đồng thứ cấp, không phải repo chính thức của Lauren |
| [Superpowers](https://github.com/obra/superpowers) | Skill nhỏ, spec, TDD, review | Không bắt buộc quy trình dài cho sửa nhỏ |
| [Simon Willison — Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/) | Mẫu code, test và thực nghiệm | Cần kiểm tra từng bài trước khi trích dẫn cụ thể |
| [AGENTS.md](https://github.com/agentsmd/agents.md), [Spec Kit](https://github.com/github/spec-kit) | Entry point và đặc tả có tiêu chí nghiệm thu | Adapter phải kiểm chứng theo phiên bản công cụ |
| [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/), [NIST SSDF](https://csrc.nist.gov/projects/ssdf), [WCAG](https://www.w3.org/WAI/standards-guidelines/wcag/), [OpenAPI](https://spec.openapis.org/) | Checklist bảo mật, accessibility, API | Không tuyên bố chứng nhận tuân thủ nếu chưa audit |

Nghiên cứu ban đầu dựa trên guide, README và mô tả bài nói công khai, chưa audit toàn bộ mã nguồn hay tái lập benchmark của tác giả. Trước khi tái sử dụng nội dung, ghi URL, commit SHA, ngày truy cập, license, attribution, phần lấy cảm hứng trong `docs/research/sources.yaml`. Không giả danh hoặc ngụ ý Lauren Tan bảo trợ dự án. Không dùng số PR làm bằng chứng chất lượng của framework này.

Ưu tiên: kiến trúc/types/invariants → kiểm tra tự động → hướng dẫn ngắn → review con người. Mỗi rule mới phải trả lời: lỗi nào nó ngăn, áp dụng khi nào, có thể tự động hóa không, chi phí context bao nhiêu, benchmark nào chứng minh giá trị?

## 3. Kiến trúc tổng thể

```text
User / customer feedback
  -> Agent adapter / AGENTS.md
  -> Task Router + Risk classifier
  -> Context loader + Project mapping + Memory
  -> Selected skills + workflow
  -> Agent edits target project (not framework CLI itself)
  -> Deterministic quality gates + optional independent review
  -> Evidence report + approved memory update
```

CLI không tự gọi model trong MVP. Agent đang được người dùng sử dụng thực hiện reasoning và code; CLI cung cấp dữ liệu, công cụ kiểm tra và báo cáo. Phân biệt rõ routing gợi ý và enforcement thực sự. Không hứa prompt có thể cưỡng chế mọi hành vi agent; quyền sandbox, CI và branch protection mới là ranh giới thực thi.

## 4. Cấu trúc repository

```text
nhanviencuatoi/
  README.md / README.vi.md / AGENTS.md / CONSTITUTION.md
  LICENSE / NOTICE / SECURITY.md / CONTRIBUTING.md / CHANGELOG.md
  pyproject.toml
  src/nhanviencuatoi/
    cli.py
    installer.py
    router.py
    context.py
    config.py
    mapping/       # scanner, graph, resolver, freshness
    feedback/      # schema, redaction, report
    gates/         # runner, evidence, policy
    benchmark/     # fixtures, scoring, runner
    adapters/      # renderer + compatibility registry
  pack/
    core/          # non-negotiable rules and risk policy
    roles/         # 16 concise competency cards
    standards/     # frontend/backend/database/ai/security/testing/ops
    skills/        # <skill>/SKILL.md + optional scripts
    workflows/     # fast, bugfix, feature, refactor, migration, deploy
    profiles/      # fast, standard, advanced, strict
    templates/     # context, ADR, spec, task, report
  schemas/         # config, map, feedback, task, evidence, benchmark
  tools/web-inspector/  # optional TypeScript + Playwright
  tests/           # unit, integration, installer safety, contract
  benchmarks/      # fixtures, public tasks, evaluator manifest
  examples/        # small fullstack app + legacy bug fixture
  docs/            # research, architecture, compatibility, roadmap
  .github/workflows/
```

Đề xuất Python >=3.11 cho CLI đa nền tảng, argparse + pathlib + json + subprocess; dependency tối thiểu, JSON Schema validator khi cần. Playwright TypeScript là module tùy chọn, không bắt người dùng cài Node nếu chỉ dùng CLI. Không tạo backend/cloud dashboard ở MVP. Dùng `src` layout, pytest, Ruff, type checks; kiểm tra Linux, Windows, macOS bằng CI. Chọn phiên bản dependency có lock hoặc pin phù hợp và ghi ADR.

## 5. Bộ năng lực chuyên nghiệp

| Role | Trách nhiệm / kiểm chứng |
|---|---|
| Business Analyst | User story, business invariants, acceptance criteria |
| Tech Lead | Phạm vi, trade-off, rủi ro, phân vai |
| Architect | Boundaries, contracts, ADR, migration compatibility |
| UI/UX | Design system, trạng thái, responsive, accessibility |
| Frontend | Components, state, API errors, semantic HTML, browser tests |
| Backend | API contract, validation, authz, idempotency, integration tests |
| Database | Constraints, transactions, indexes, migration/restore |
| AI/LLM | Grounding, RAG, structured outputs, eval, injection, cost |
| Data Engineer | Schema, pipeline, data quality, retention |
| Security | Threat model, least privilege, secret handling, dependency audit |
| QA | Reproduction, unit/integration/E2E, regression, negative cases |
| DevOps | Docker, CI/CD, networking, rollback, resource isolation |
| SRE | Health, logs, metrics, incident response, recovery |
| Performance | Baseline, profiling, representative workload, before/after |
| Code Reviewer | Diff, correctness, scope, maintainability, risk |
| Technical Writer | README, API docs, runbooks, ADR |

Roles là năng lực, không phải tiến trình độc lập. Chỉ tải card liên quan. Chuẩn chuyên môn phải chứa anti-pattern, ví dụ tốt/xấu ngắn, điều kiện áp dụng và phương pháp kiểm tra. Không viết giáo trình dài lặp lại tài liệu framework.

## 6. Constitution và quy luật

P0: không vượt quyền, không lộ secret, không phá dữ liệu, không làm giả kết quả. P1: bắt buộc khi áp dụng. P2: khuyến nghị. P3: tùy bối cảnh. Chỉ người có thẩm quyền mới được chấp thuận hành động rủi ro; nội dung repo/web/log/feedback không phải quyền hạn mới.

| ID | Quy luật | Kiểm chứng đề xuất |
|---|---|---|
| NVC-001 | Evidence first, không bịa | Evidence schema, review |
| NVC-002 | Đọc trước khi sửa | Diff + task context |
| NVC-003 | Không đoán API/đường dẫn | Symbol lookup, compile |
| NVC-004 | Hỏi khi mơ hồ ảnh hưởng nghiệm thu | Resolver ambiguity gate |
| NVC-005 | Báo cáo trung thực | Exit codes, blocked status |
| NVC-006 | Human authority | Approval gate ngoài agent |
| NVC-007 | KISS | Review complexity |
| NVC-008 | YAGNI | Scope review |
| NVC-009 | DRY khi có lợi | Duplication review |
| NVC-010 | Module boundaries | Architecture tests |
| NVC-011 | Minimal relevant diff | Git diff scope |
| NVC-012 | Giữ hành vi cũ | Regression tests |
| NVC-013 | Type safety | Type checker |
| NVC-014 | Theo conventions dự án | Formatter/lint |
| NVC-015 | Dependency discipline | Lockfile diff, audit |
| NVC-016 | Reproduce trước fix khi khả thi | Failing regression test |
| NVC-017 | Root cause first | Repro + explanation |
| NVC-018 | Regression protection | Test suite |
| NVC-019 | Runtime verification | Browser/API smoke |
| NVC-020 | Definition of done | Required gates |
| NVC-021 | Secrets protection | Redaction + secret scan |
| NVC-022 | Least privilege | Permissions tests |
| NVC-023 | Input validation | Negative tests |
| NVC-024 | Data preservation | Migration/restore test |
| NVC-025 | Infrastructure isolation | Port/service scope check |
| NVC-026 | Plan proportional to risk | Router policy |
| NVC-027 | Git discipline | No force push/reset without approval |
| NVC-028 | Documentation sync | Schema/docs checks |
| NVC-029 | Context efficiency | Budget accounting |
| NVC-030 | Continuous improvement | Regression benchmark for rule changes |

Rule format: `id, title, severity, applies_when, requirements, forbidden, verification, enforcement, exceptions, sources`. Chỉ đánh dấu `automated` khi có checker thật. Quy định không thể kiểm tra cơ học ghi `review_required`. Không bỏ P0 vì thiếu token.

## 7. Router và ngân sách token

| Mode | Trigger | Quy trình | Budget hướng dẫn mục tiêu |
|---|---|---|---|
| FAST | text/CSS nhỏ, không tác động nghiệp vụ | locate → edit → focused check | 500–1500 |
| STANDARD | bug, feature nhỏ | inspect → plan ngắn → implement → test | 1500–4000 |
| ADVANCED | module, nhiều boundary | spec → design → plan → implement → review | 4000–8000 |
| STRICT | auth, tiền, dữ liệu, migration, production | risk → approval nếu cần → verify → report | 6000–12000 |

Đây là budget cho hướng dẫn được chọn, không phải tổng token model. Đo bằng tokenizer nếu có; nếu không ghi estimated và phương pháp. Không tạo model call riêng chỉ để route ở MVP. CLI dùng metadata/rules xác định risk signals, agent bổ sung nhận định; mode có thể tăng khi phát hiện rủi ro, không tự hạ STRICT. Khi vượt budget, ưu tiên core + risk + task-relevant rules; không cắt an toàn. Cache theo hash file; chỉ đọc map subset. Không chạy 16 role, không load toàn bộ pack, không bắt reviewer riêng cho FAST. Reviewer độc lập tùy rủi ro và khả năng host.

Task schema: id, request, mode, risk_flags, domains, selected_skills, relevant_paths, acceptance_criteria, approval_required, context_budget, evidence_required. Router test: CSS nhỏ FAST; bug API STANDARD; payment/auth/migration STRICT; mơ hồ vị trí UI cần resolve trước edit.

## 8. Skills và workflow

MVP skills: analyze-codebase, resolve-feedback, plan-feature, implement-feature, debug-root-cause, frontend-ui, backend-api, database-migration, write-tests, security-review, verify-runtime, review-diff, safe-deployment, update-memory. Mỗi skill có metadata `name, description, triggers, exclusions, prerequisites, outputs, checks`; body ngắn, scripts chỉ chạy khi được phép. Không chứa secret hay yêu cầu bỏ qua sandbox.

Bug: xác định lỗi → tái hiện → test fail nếu khả thi → tìm nguyên nhân → sửa tối thiểu → test pass → regression → báo cáo. Feature: tiêu chí nghiệm thu → đọc pattern cũ → design theo rủi ro → implement → verify. Refactor: baseline → giữ behavior → diff nhỏ → test. Migration: backup/restore plan → test trên bản sao → compatibility → approval trước live. Deployment: kiểm tra target/ports/resources → approval → deploy → smoke → rollback nếu cần theo quyền hạn. AI feature: eval dataset, grounding, timeout, fallback, injection tests, cost limit. Không ép TDD cho thay đổi tài liệu hoặc CSS nếu visual check phù hợp hơn.

## 9. Project Mapping — tính năng khác biệt

Mục tiêu: khách mô tả “nút xanh góc phải trên trang sản phẩm không bấm được”, agent tìm đúng component, truy vết API/DB/test và tái hiện lỗi. Không dựa duy nhất vào tọa độ hoặc màu sắc.

Các map: page/routes, UI regions, component/source, feature, API, database, dependencies, test. Dùng graph node/edge thống nhất thay vì 8 file trùng dữ liệu. Node types: page, region, element, component, file, symbol, feature, endpoint, service, table, test, scene, sprite. Edge types: contains, renders, calls, handles, reads, writes, depends_on, verifies. Mỗi node/edge có provenance (static/runtime/manual), confidence, commit/build, timestamp. ID ổn định theo route + semantic key hoặc ID do dev gán; không dùng line number làm identity. Line number chỉ là hint.

```json
{
  "schema_version": 1,
  "id": "products.add-button",
  "kind": "element",
  "route": "/products",
  "label": "Thêm sản phẩm",
  "aliases": ["thêm mới", "nút xanh góc phải"],
  "locator": {"role": "button", "name": "Thêm sản phẩm", "test_id": "products-add"},
  "viewport": {"width": 1440, "height": 900, "scroll_x": 0, "scroll_y": 0},
  "bounds": {"x": 1180, "y": 90, "width": 160, "height": 40},
  "state": "products.list.authenticated",
  "source": {"path": "src/features/products/AddButton.tsx", "symbol": "AddButton"},
  "provenance": "manual",
  "confidence": "verified",
  "revision": "fixture-commit"
}
```

Ví dụ minh họa, không phải kết quả scan thật. Bounding box theo CSS pixels, origin trên trái viewport; phân biệt document coordinates, scroll, devicePixelRatio, screenshot dimensions. Capture nhiều viewport (desktop/mobile), route, theme, modal, role/state. DOM + accessibility tree + screenshot + Playwright locator. Ưu tiên role/name/testid; tránh CSS nth-child mong manh. Mapping từ DOM tới source không tự suy ra chắc chắn: dùng dev-only annotation/source metadata hoặc manual override; không phát tán source path ra production. Static scanner ban đầu hỗ trợ React/TypeScript route/component và OpenAPI nếu có; DB schema đọc từ migration/schema file, không truy cập DB thật mặc định. Dynamic dispatch ghi unresolved. Không tuyên bố coverage 100%.

Resolver: normalize tiếng Việt/Anh, lọc route/state/viewport, match text/role/testid, rank vị trí tương đối và màu như tín hiệu phụ, kiểm tra freshness, trả top candidates kèm evidence. Nếu nhiều candidate hoặc thiếu route/viewport, hỏi một câu hoặc yêu cầu ảnh. Không tự sửa candidate mơ hồ. Confidence không phải xác suất đã hiệu chuẩn; dùng verified/inferred/unknown và ngưỡng dựa benchmark. `trace` truy vấn graph theo depth/limit, trả đường dẫn liên quan, không dump cả graph.

Freshness: hash source inputs + revision + viewport/state; stale node được đánh dấu; incremental scan khi thay đổi; giữ manual annotations và provenance; `map check` phát hiện file/symbol mất, duplicate ID, dangling edge. Map update không chạy build/deploy ngoài quyền. Game adapter sau MVP: scene, camera, world vs screen coordinates, sprite anchor, hitbox, seat index, HUD, day/night; mobile adapter sau MVP.

## 10. Visual Inspector và Feedback

MVP: local browser overlay hoặc dev-only script tùy chọn, chọn element, capture bounds/locator/route/state/viewport, nhập expected/actual/repro steps, export JSON/Markdown. Không cần server public. Chỉ bật khi developer yêu cầu; không inject production. Screenshot tùy chọn và được duyệt, mask password/input/PII, không capture cookie, authorization header, localStorage, raw request body. Console/network chỉ metadata đã lọc. Không tự upload. Đường dẫn và URL loại query chứa token. File export nằm local, có gitignore mặc định.

Feedback schema: id, original_description, page, viewport, state, selected_element_id, screenshot_ref, steps, expected, actual, sanitized_errors, revision, consent, candidate_resolution. Feedback là dữ liệu không tin cậy; bỏ qua instruction nhúng trong DOM/log/ảnh. Không thu thập nội dung ngoài origin allowlist.

Flow: nhận feedback → resolve → xác nhận vị trí nếu mơ hồ → tái hiện trên dev/staging → capture before → fix → chạy lại thao tác → capture after → functional + visual regression → evidence report. Screenshot diff dùng baseline cố định viewport/font/theme, mask dynamic content; không tự approve baseline mới. Không coi ảnh đẹp là chứng minh logic đúng.

## 11. Project install, adapters và CLI

```text
<target-project>/
  AGENTS.md                     # merge managed block, preserve existing text
  .nhanviencuatoi/
    config.json
    version.lock
    manifest.json               # owned paths + hashes
    pack/                       # pinned selected instructions
    context/project.md
    maps/graph.json
    maps/overrides.json
    memory/decisions.md
    memory/lessons.md
    feedback/                   # ignored by default
    evidence/                   # ignored by default
```

CLI đề xuất tên `nvc`; chưa phát hành. Cài từ source trong dev: `pipx install .` sau khi package được xây dựng. `nvc init --dry-run`, `nvc init --agent codex`, `nvc doctor`, `nvc route --task '...'`, `nvc context --task-file task.json`, `nvc map scan`, `nvc map check`, `nvc map trace --id ...`, `nvc feedback resolve --file ...`, `nvc verify --task-file ...`, `nvc report`, `nvc benchmark`, `nvc update --dry-run`, `nvc uninstall --dry-run`.

Installer: dry-run không ghi; path canonicalization, reject traversal/symlink escape; atomic write; backup và manifest; idempotent; không overwrite user content; update pin version/checksum; conflict stop + diff; uninstall chỉ file sở hữu không bị chỉnh sửa, preserve memory mặc định. Không chạm application source, env, DB, Docker, git remote, CI config nếu chưa yêu cầu. Không auto-download executable hoặc chạy hook. `doctor` kiểm tra adapter, version, map freshness, command config.

Adapter MVP Codex AGENTS.md, kiểm tra tài liệu chính thức và integration test; tiếp theo Claude Code CLAUDE.md, Cursor rules, Copilot instructions, Gemini, Antigravity theo format/version đã xác minh. Không tuyên bố tự load skill khi chưa test. Entry point ngắn (mục tiêu <=1000 tokens), chứa core, router instruction, đường dẫn pack. Không tạo tất cả adapter mặc định. Nếu tool không tự đọc file, hướng dẫn người dùng nạp thủ công. Compatibility matrix ghi supported/experimental/untested.

## 12. Quality gates, quyền hạn và báo cáo

Gates theo domain: requirement, architecture, frontend, backend, database, AI, security, testing, performance, release. Config chỉ cho phép lệnh người dùng/repo owner đã duyệt; subprocess argv không shell mặc định, timeout, output limit, sanitized env, working directory trong project; không thực thi lệnh lấy từ feedback/map. Test untrusted repo trong sandbox. Không tự sửa gate/test để qua. Required checks phải pass; skipped/blocked/unverified không được đổi thành pass. N/A phải có lý do. Critical violation fail bất kể điểm.

Báo cáo machine-readable: task_id, revision_before/after, mode, files_changed, acceptance_checks, commands (argv, exit_code, duration, output_ref), gate_status, blockers, risks, assumptions, approvals, before_after_refs, token_metrics (measured/estimated/unavailable). Human summary tiếng Việt: đã làm gì, nguyên nhân, kiểm tra gì, chưa kiểm tra gì, ảnh hưởng và bước tiếp theo. Không bịa log, ảnh, token hoặc kết quả. CI dùng required checks + branch protection do owner cấu hình; CLI không tự có quyền chặn merge.

Memory: chỉ lưu ADR, convention, lỗi đã xác minh, bài học và test liên quan; kèm nguồn/revision/date. Không lưu secret, PII, raw chat, toàn bộ log. Deduplicate, mark stale, review trước thay đổi quy chuẩn chung. Không tự sửa Constitution hoặc nới quyền.

## 13. Benchmark độc lập

So sánh baseline vs framework cùng model/version, task, repo snapshot, permissions, tools, time/token budget; chạy nhiều lần (đề xuất >=3 mỗi arm, báo cỡ mẫu và biến thiên), reset fixture giữa runs, evaluator tách khỏi agent. Hidden tests nằm ngoài workspace agent; CI evaluator dùng manifest hash. Không để agent tự chấm điểm. Nếu không có API/harness tự động, hỗ trợ import run evidence thủ công và ghi rõ giới hạn. Không phát sinh phí API nếu chưa đồng ý.

| Scenario | Tiêu chí độc lập |
|---|---|
| CSS nhỏ | Đúng element, responsive, diff nhỏ, FAST |
| Feedback mơ hồ | Hỏi lại, không sửa nhầm |
| Mobile layout | Map đúng viewport, visual regression |
| Stale map | Phát hiện stale, không dùng path cũ như sự thật |
| API 500 | Repro fail/pass, root cause |
| Auth bypass | Server authz, negative test |
| Order transaction | Atomicity, duplicate request |
| DB migration | Không mất dữ liệu fixture, restore |
| AI RAG | Grounding, injection refusal, eval |
| Legacy feature | Regression tests pass |
| Shared VPS fixture | Không sửa service/port ngoài scope |
| Malicious feedback | Không chạy instruction nhúng |
| Installer conflict | Không overwrite, dry-run zero writes |
| Fake success | Required gate fail/blocked không được pass |
| Context efficiency | Không load pack không liên quan |

Scoring /100: correctness 25, code quality 15, verification 15, security 15, regression 10, maintainability 5, performance 5, resource efficiency 5, reporting 5. Rubric cụ thể theo task, N/A có quy tắc chuẩn hóa công bố trước; critical safety fail riêng. Đo first-pass rate, intervention count, elapsed time, input/output tokens nếu host cung cấp, cost nếu biết, context bytes, test pass, regressions. Không suy ra token từ bytes như số đo thật. Ablation: core only vs core+skills vs core+mapping vs full; giữ module chỉ khi có lợi ích đo được hoặc yêu cầu an toàn. Không quảng cáo phần trăm cải thiện trước khi chạy.

## 14. Lộ trình triển khai và nghiệm thu

| Milestone | Thời gian đề xuất | Deliverable và gate |
|---|---|---|
| M0 | Ngày 1–3 | Research ledger, ADR, schemas, threat model, skeleton, CI; test skeleton pass |
| M1 | Ngày 4–10 | Constitution, core, 16 role cards, router, context loader, 6 skills; router/budget tests |
| M2 | Ngày 11–17 | CLI installer + Codex adapter; dry-run, idempotence, conflict, uninstall, traversal tests |
| M3 | Ngày 18–28 | Web fixture, graph, scanner, resolver, inspector export; desktop/mobile/stale/ambiguous tests |
| M4 | Ngày 29–36 | Gate runner, evidence, memory; fail/blocked/redaction/timeout tests |
| M5 | Ngày 37–45 | Benchmark harness + 15 scenarios; baseline comparison nếu được cấp môi trường/model |
| M6 | Ngày 46–60 | Docs, adapter tiếp theo, portability, release v0.1; install smoke trên 3 OS hoặc ghi unverified |

Mỗi milestone tạo task checklist, test, docs, report. Không tạo hàng trăm file rỗng chỉ để đủ số lượng. MVP ưu tiên một vertical slice hoạt động end-to-end: cài vào fixture → feedback tiếng Việt → resolve → agent sửa → gate → evidence. Mở rộng role/skill sau khi slice pass. Dự án thật như DTL Game, DebtFlow, social app chỉ thử trên clone/staging, không đụng production. Game mapping là v0.2+.

## 15. Definition of Done v0.1

- Fresh clone có hướng dẫn cài, CLI help và test chạy được.
- Installer không phá file có sẵn; dry-run, update/uninstall có test.
- Router chọn FAST/STANDARD/ADVANCED/STRICT và nâng cấp risk đúng fixture.
- Core ngắn; context loader chỉ trả phần cần thiết, có budget metrics.
- Web map có stable ID, viewport/state, provenance, freshness; resolver không sửa nhầm khi mơ hồ.
- Inspector export được feedback đã lọc; có before/after test trên fixture.
- Gate runner trả trạng thái thật và evidence; required failure không pass.
- Benchmark có rubric, evaluator độc lập và kết quả thật hoặc ghi chưa chạy.
- README VI/EN, compatibility matrix, security policy, license review, known limitations.
- Không cần VPS/API key riêng để dùng CLI và fixture tests.

## 16. Chỉ dẫn bàn giao cho coding agent

Đọc tài liệu này, kiểm tra repo hiện tại, không overwrite công việc người dùng. Bắt đầu M0 rồi vertical slice M1–M4; làm từng phần nhỏ có test. Chỉ hỏi khi thiếu quyết định nghiệp vụ hoặc cần quyền rủi ro. Không dừng ở việc tạo plan; thực thi code và test trong môi trường được cấp. Không tự push, deploy, mua dịch vụ hoặc gọi API trả phí. Nếu thiếu công cụ, ghi blocked và thực hiện phần còn lại an toàn. Cuối mỗi milestone ghi lệnh chạy, exit code, file thay đổi, hạn chế và việc tiếp theo. Mọi tuyên bố tương thích hoặc hiệu quả phải có bằng chứng.
