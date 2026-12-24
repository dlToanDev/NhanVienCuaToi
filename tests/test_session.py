"""One command to start a task, one to finish it."""

import json
import sys

import pytest
from conftest import commit, git
from govproject import lines, put

from nhanviencuatoi import resources
from nhanviencuatoi.cli import main
from nhanviencuatoi.context import estimate_tokens
from nhanviencuatoi.gates import approval
from nhanviencuatoi.paths import HOME

TASK = f"{HOME}/task.json"


@pytest.fixture
def run(project, capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.chdir(project)

    def call(*args):
        code = main(list(args))
        out = capsys.readouterr()
        return code, out.out + out.err
    call("init", "--agent", "claude")
    commit(project, "[A](nvc): install tool")
    return call


def use_gate(project, code="print('fine')"):
    path = project / HOME / "config.json"
    config = json.loads(path.read_text("utf-8"))
    config["gates"] = [{"id": "unit", "domain": "testing", "argv": [sys.executable, "-c", code]}]
    path.write_text(json.dumps(config), encoding="utf-8")
    approval.record(project, approval.gates_fingerprint(config))
    commit(project, "[U](nvc): add gate")


def saved(project):
    return json.loads((project / TASK).read_text("utf-8"))


# -- prepare ------------------------------------------------------------------------------------

def test_prepare_is_one_short_answer(run, project):
    put(project, "src/pages/Home.tsx", lines(190))
    commit(project, "[A](home): add page")
    code, out = run("prepare", "Thêm ô tìm kiếm", "--path", "src/pages/Home.tsx")
    assert code == 0 and saved(project)["mode"] == "STANDARD"
    assert "src/pages/Home.tsx: page, 190/200 lines" in out
    assert "feature/" in out and "nvc verify" in out
    assert estimate_tokens(out) <= 780
    assert "Core rules" not in out  # the agent already has them


@pytest.mark.parametrize("text", ["Tích hợp thanh toán VNPay", "Sửa lỗi đăng nhập",
                                  "Viết migration cho bảng orders",
                                  "Deploy bản mới lên production"])
def test_risk_rules_are_printed_in_full_and_only_the_relevant_ones(run, project, text):
    out = run("prepare", text)[1]
    policy = (resources.pack_root() / "core/risk-policy.md").read_text("utf-8")
    flags = saved(project)["risk_flags"]
    rows = {r.split("**")[1]: r for r in policy.splitlines() if r.startswith("- **")}
    for name, row in rows.items():
        assert (row in out) is bool(set(name.split(" / ")) & set(flags)), name
    assert "how to undo it" in out and "never approval" in out and "`unverified`" in out
    assert estimate_tokens(out) <= 1560
    assert ("A person must approve first" in out) is saved(project)["approval_required"]


def test_prepare_names_unfinished_work_and_keeps_it_on_a_second_call(run, project):
    put(project, "draft.txt", "mine\n")
    out = run("prepare", "Fix login error")[1]
    assert "draft.txt" in out and "never edit, stage or commit" in out
    put(project, "src/a.ts", lines(3))
    out = run("prepare", "Fix login error")[1]
    assert saved(project)["unfinished"] == ["draft.txt"] and "src/a.ts" not in out
    commit(project, "[F](login): fix error")
    run("prepare", "Fix login error")
    assert saved(project)["unfinished"] == []  # a new start


def test_a_commit_task_is_about_the_changed_files(run, project):
    put(project, "src/a.ts", lines(3))
    out = run("prepare", "Commit và push code")[1]
    assert "src/a.ts" in out and "never edit" not in out
    assert "two reasons are two commits" in out


def test_adding_a_path_prints_only_what_is_new(run, project):
    first = run("prepare", "Thêm ô tìm kiếm")[1]
    out = run("prepare", "--path", "src/auth/login.ts")[1]
    assert saved(project)["mode"] == "STRICT" and "**auth**" in out
    repeated = [r for r in first.splitlines() if r.startswith("- ") and r in out]
    assert repeated == []
    again = run("prepare", "--path", "src/auth/login.ts")[1]
    assert "nothing new" in again and estimate_tokens(again) < 105


def test_without_a_request_the_task_is_resumed(run, project):
    assert run("prepare")[0] == 2
    run("prepare", "Thêm ô tìm kiếm")
    put(project, "src/a.ts", lines(3))
    commit(project, "[A](search): add box")
    put(project, "src/b.ts", lines(3))
    out = run("prepare")[1]
    for text in ("Thêm ô tìm kiếm", "[A](search): add box", "src/b.ts", "not verified yet"):
        assert text in out


def test_project_notes_and_memory_are_shown_when_they_say_something(run, project):
    assert "Notes" not in run("prepare", "Thêm ô tìm kiếm")[1]
    notes = project / HOME / "context/project.md"
    notes.write_text(notes.read_text("utf-8").replace("- Never touch:", "- Never touch: billing/"),
                     encoding="utf-8")
    run("memory", "add", "--kind", "lesson", "--text", "Run seed first", "--source", "README.md")
    out = run("prepare", "Thêm ô tìm kiếm")[1]
    assert "Never touch: billing/" in out and "Run seed first" in out
    assert "Run locally:" not in out
    put(project, "README.md", "changed\n")
    out = run("prepare", "Thêm ô tìm kiếm")[1]
    assert "Run seed first" not in out and "1 stale" in out


def test_unclear_ui_location_is_stated(run):
    assert "nvc feedback resolve" in run("prepare", "Nút góc phải trên bị lỗi")[1]


def test_details_are_available_on_demand(run):
    code, out = run("context", "--show", "governance/size", "--show", "skills/write-tests")
    assert code == 0 and "Governance: size" in out and "# write-tests" in out
    assert "Core rules" not in out
    assert run("context", "--show", "../config")[0] == 2
    assert run("context", "--show", "governance/none")[0] == 2


def test_every_selectable_guide_has_a_one_line_brief():
    from nhanviencuatoi.packmeta import load_docs
    for kind in ("governance", "standards", "workflows"):
        for name, doc in load_docs(kind).items():
            assert 20 < len(doc.meta.get("brief", "")) <= 200, (kind, name)


# -- verify -------------------------------------------------------------------------------------

def test_verify_needs_no_arguments_and_is_short(run, project):
    use_gate(project)
    run("prepare", "Sửa API trả lỗi 500")
    put(project, "src/a.ts", lines(3))
    code, out = run("verify")
    assert code == 0 and "PASSED" in out and "unit" in out
    assert estimate_tokens(out) <= 210
    assert "Báo cáo" in run("verify", "--full")[1]


def test_verify_without_a_task_says_what_to_do(run):
    code, out = run("verify")
    assert code == 2 and "nvc prepare" in out


def test_verify_shows_why_a_gate_failed(run, project):
    use_gate(project, "import sys; print('x\\n' * 500 + 'expected 3 got 4'); sys.exit(1)")
    run("prepare", "Sửa API trả lỗi 500")
    code, out = run("verify")
    assert code == 1 and "FAILED" in out and "expected 3 got 4" in out
    assert estimate_tokens(out) <= 870


def test_verify_shows_the_violation_and_the_remedy(run, project):
    use_gate(project)
    run("prepare", "Sửa API trả lỗi 500")
    put(project, "src/a.service.ts", lines(501))
    code, out = run("verify")
    assert code == 1 and "file-size src/a.service.ts: 501 (max 500)" in out
    assert "extract one responsibility" in out


def test_verify_refreshes_the_map_only_when_files_came_or_went(run, project):
    use_gate(project)
    put(project, "src/a.ts", lines(3))
    run("map", "scan")
    commit(project, "[A](x): add module")
    run("prepare", "Sửa API trả lỗi 500")
    graph = project / HOME / "maps/graph.json"
    before = graph.read_bytes()
    put(project, "src/a.ts", lines(4))
    assert run("verify")[0] == 0 and graph.read_bytes() == before
    put(project, "src/b.ts", lines(3))
    code, out = run("verify")
    assert code == 0 and "maps/graph.json" in out and "same commit" in out
    assert "src/b.ts" in json.loads(graph.read_text("utf-8"))["inputs"]


def test_verify_never_accepts_a_new_risk_by_itself(run, project):
    use_gate(project)
    run("prepare", "Sửa API trả lỗi 500")
    put(project, "src/auth/session.ts", lines(3))
    code, out = run("verify")
    assert code != 0 and "PASSED" not in out and "**auth**" in out
    assert "auth" in saved(project)["risk_flags"] and saved(project)["mode"] == "STRICT"


def test_verify_still_demands_a_person_for_migrations(run, project):
    use_gate(project)
    run("prepare", "Sửa API trả lỗi 500")
    put(project, "db/migrations/1.sql", "select 1;\n")
    for _ in range(2):
        code, out = run("verify")
        assert code == 3 and "PASSED" not in out and "nvc approve" in out


def test_verify_checks_commits_made_since_prepare(run, project):
    use_gate(project)
    run("prepare", "Sửa API trả lỗi 500")
    put(project, "README.md", "x\n")
    commit(project, "wip")
    code, out = run("verify")
    assert code == 1 and "commit" in out


def test_verify_reports_unfinished_work_that_ended_up_in_a_commit(run, project):
    use_gate(project)
    put(project, "draft.txt", "mine\n")
    run("prepare", "Sửa API trả lỗi 500")
    assert "draft.txt" not in run("verify")[1]
    commit(project, "[F](api): fix error")
    assert "draft.txt" in run("verify")[1]


def test_verify_says_what_to_do_when_the_project_has_no_gate(run, project):
    run("prepare", "Sửa API trả lỗi 500")
    code, out = run("verify")
    assert code == 3 and "BLOCKED" in out and "run the project's own tests" in out


def test_old_debt_is_announced_before_work_starts(run, project):
    put(project, "src/a.service.ts", lines(520))
    commit(project, "[A](a): add service")
    (project / HOME / "governance-baseline.json").unlink()
    run("baseline", "create")
    assert "src/a.service.ts file-size 520" in run("prepare", "Fix wrong label")[1]
    for i in range(8):
        put(project, f"src/b{i}.service.ts", lines(510))
    (project / HOME / "governance-baseline.json").unlink()
    run("baseline", "create")
    out = run("prepare", "Fix other label", "--path", "src/b1.service.ts")[1]
    assert "src/b1.service.ts file-size 510" in out and "src/a.service.ts file-size" not in out


def test_the_commit_check_is_left_to_the_hooks_when_they_are_installed(run):
    assert "nvc commit check" in run("prepare", "Fix label and commit")[1]
    run("hooks", "install")
    assert "nvc commit check" not in run("prepare", "Fix label and commit")[1]


def test_a_missing_security_gate_is_explained(run, project):
    use_gate(project)
    run("prepare", "Sửa lỗi đăng nhập")
    code, out = run("verify")
    assert code == 3 and "BLOCKED" in out
    assert "check security yourself" in out and "stays blocked" in out


def test_the_feature_map_is_mentioned_only_when_the_project_has_one(run, project):
    assert "features.json" not in run("prepare", "Thêm ô tìm kiếm")[1]
    put(project, f"{HOME}/maps/features.json", '{"schema_version": 1, "features": []}')
    assert "features.json" in run("prepare", "Thêm ô tìm kiếm")[1]


def test_a_hook_names_each_warning_instead_of_counting_it(run, project):
    put(project, "src/pages/Home.tsx", lines(190))
    git(project, "add", "-A")
    code, out = run("hooks", "run", "pre-commit")
    assert code == 0 and "file-size-near src/pages/Home.tsx" in out and "plan the split" in out
    assert "NOT_RUN" not in out and "new warning" not in out and len(out.splitlines()) == 3
    put(project, "src/pages/Home.tsx", lines(201))
    git(project, "add", "-A")
    code, out = run("hooks", "run", "pre-commit")
    assert code == 1 and "file-size src/pages/Home.tsx" in out and "extract one" in out


def test_verify_names_new_warnings_so_nobody_has_to_look_them_up(run, project):
    use_gate(project)
    run("prepare", "Sửa API trả lỗi 500")
    put(project, "src/pages/Home.tsx", lines(190))
    code, out = run("verify")
    assert code == 0 and "PASSED" in out
    assert "warning: file-size-near src/pages/Home.tsx" in out and "plan the split" in out


def test_with_hooks_one_verify_is_enough_for_several_commits(run, project):
    assert "before committing: nvc verify" in run("prepare", "Thêm ô tìm kiếm")[1]
    run("hooks", "install")
    out = run("prepare", "Thêm ô tìm kiếm")[1]
    assert "once, before the last commit: nvc verify" in out and "hook" in out
    assert "before committing: nvc verify" not in out


def test_commands_suggested_by_verify_exist_and_work(run, project):
    run("prepare", "Fix typo in the footer")
    put(project, "deploy/prod.env.ts", lines(3))
    out = run("verify")[1]
    assert "route --escalate" not in out and "nvc prepare --path" in out
    assert run("prepare", "--path", "deploy/prod.env.ts")[0] == 0
    assert "not in the task" not in run("verify")[1]


def test_risky_files_the_owner_left_unfinished_block_but_are_not_offered_to_the_agent(run, project):
    put(project, "deploy/local.ts", lines(3))
    run("prepare", "Fix typo in the footer")
    code, out = run("verify")
    assert code == 3 and "deploy/local.ts" in out
    assert "leave them alone" in out and "not in the task" not in out
