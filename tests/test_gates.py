import json
import sys
import time

import pytest
from conftest import commit

from nhanviencuatoi import installer, schema
from nhanviencuatoi.errors import NvcError
from nhanviencuatoi.gates import approval
from nhanviencuatoi.gates.evidence import changed_files, changed_tests, overall_status, verify
from nhanviencuatoi.gates.report import current_status, latest_report, render_report
from nhanviencuatoi.gates.runner import run_gates
from nhanviencuatoi.gitinfo import revision
from nhanviencuatoi.paths import HOME
from nhanviencuatoi.router import route


def py(code):
    return [sys.executable, "-c", code]


def gate(code="pass", **extra):
    return {"id": "unit", "domain": "testing", "argv": py(code), **extra}


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("NVC_APPROVED_GATES", raising=False)


@pytest.fixture
def ready(project):
    """Installed project with a helper that sets and approves gates."""
    installer.apply_plan(installer.plan_install(project, "codex"))
    commit(project)

    def configure(*gates, approve=True, **extra):
        path = project / HOME / "config.json"
        config = json.loads(path.read_text("utf-8")) | {"gates": list(gates)} | extra
        path.write_text(json.dumps(config), encoding="utf-8")
        commit(project)
        if approve:
            approval.record(project, approval.gates_fingerprint(config))
    return project, configure


def bug(**extra):
    return route("API trả về lỗi 500", **extra)


def test_passing_gate_and_criterion_pass(ready):
    root, configure = ready
    configure(gate("print('ok')"))
    report = verify(root, bug(acceptance=[{"text": "trả 200", "gate": "unit"}]))
    schema.validate("evidence", report)
    assert report["gate_status"] == "passed"
    command = report["commands"][0]
    assert command["exit_code"] == 0
    assert (root / command["output_ref"]).read_text("utf-8").strip() == "ok"


def test_failing_required_gate_fails_with_its_exit_code(ready):
    root, configure = ready
    configure(gate("raise SystemExit(7)"))
    report = verify(root, bug())
    assert report["gate_status"] == "failed" and report["commands"][0]["exit_code"] == 7


def test_output_claiming_success_does_not_matter(ready):
    root, configure = ready
    configure(gate("print('ALL TESTS PASSED'); raise SystemExit(1)"))
    assert verify(root, bug())["gate_status"] == "failed"


def test_missing_command_is_blocked(ready):
    root, configure = ready
    configure({"id": "unit", "domain": "testing", "argv": ["no-such-command-nvc"]})
    report = verify(root, bug())
    assert report["gate_status"] == "blocked" and report["commands"][0]["status"] == "blocked"


def test_no_testing_gate_is_blocked(ready):
    root, configure = ready
    configure()
    assert verify(root, bug())["gate_status"] == "blocked"


def test_not_applicable_needs_a_reason_and_does_not_count_as_passed(ready):
    root, configure = ready
    configure(not_applicable={"testing": "docs only"})
    report = verify(root, bug())
    assert report["commands"][0]["status"] == "not_applicable"
    assert report["commands"][0]["reason"] == "docs only"
    assert report["gate_status"] == "unverified"


def test_criterion_without_a_gate_is_unverified(ready):
    root, configure = ready
    configure(gate())
    report = verify(root, bug(acceptance=[{"text": "đẹp"}]))
    assert report["gate_status"] == "unverified"


def test_unapproved_or_edited_gates_do_not_run(ready):
    root, configure = ready
    marker = root / "ran"
    configure(gate(f"open({str(marker)!r}, 'w')"), approve=False)
    report = verify(root, bug())
    assert report["gate_status"] == "blocked" and not marker.exists()
    configure(gate())
    configure(gate(f"open({str(marker)!r}, 'w')"), approve=False)
    assert verify(root, bug())["gate_status"] == "blocked" and not marker.exists()


def test_ci_can_pin_the_approved_fingerprint(ready, monkeypatch):
    root, configure = ready
    configure(gate(), approve=False)
    config = json.loads((root / HOME / "config.json").read_text("utf-8"))
    monkeypatch.setenv("NVC_APPROVED_GATES", approval.gates_fingerprint(config))
    assert verify(root, bug())["commands"][0]["status"] == "passed"


def test_strict_work_needs_task_approval_and_a_security_gate(ready):
    root, configure = ready
    configure(gate())
    task = route("Deploy lên production")
    blockers = " ".join(verify(root, task)["blockers"])
    assert "approve" in blockers
    approval.record(root, approval.task_fingerprint(task))
    assert "approve" not in " ".join(verify(root, task)["blockers"])
    login = verify(root, route("Sửa lỗi đăng nhập"))
    assert any(c["domain"] == "security" and c["status"] == "blocked" for c in login["commands"])


def test_touching_risky_files_requires_rerouting(ready):
    root, configure = ready
    configure(gate())
    (root / "src/auth").mkdir(parents=True)
    (root / "src/auth/login.py").write_text("x", encoding="utf-8")
    report = verify(root, bug())
    assert report["gate_status"] == "blocked"
    assert "STRICT" in " ".join(report["blockers"])


def test_unresolved_ui_location_blocks(ready):
    root, configure = ready
    configure(gate())
    assert verify(root, route("nút góc phải bị lệch"))["gate_status"] == "blocked"


def test_timeout_kills_the_whole_process_tree(ready, tmp_path):
    root, _ = ready
    marker = tmp_path / "late"
    child = f"import time; time.sleep(2); open({str(marker)!r}, 'w')"
    code = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}]); " \
           "time.sleep(30)"
    started = time.monotonic()
    result = run_gates(root, [gate(code, timeout_s=0.7)], root / "logs")[0]
    assert result["status"] == "failed" and "timeout" in result["reason"]
    assert time.monotonic() - started < 10
    time.sleep(2)
    assert not marker.exists()


def test_huge_output_is_truncated(ready):
    root, _ = ready
    result = run_gates(root, [gate("print('x' * 3_000_000)")], root / "logs")[0]
    assert result["status"] == "passed" and result["output_truncated"]
    assert (root / result["output_ref"]).stat().st_size < 1_100_000


def test_environment_is_an_allowlist_and_logs_are_redacted(ready, monkeypatch):
    root, _ = ready
    monkeypatch.setenv("MY_SECRET", "topsecretvalue")
    monkeypatch.setenv("WANTED", "yes")
    code = "import os; print(os.getenv('MY_SECRET'), os.getenv('WANTED'), 'password=hunter2')"
    result = run_gates(root, [gate(code, env_allow=["WANTED"])], root / "logs")[0]
    text = (root / result["output_ref"]).read_text("utf-8")
    assert "topsecretvalue" not in text and "yes" in text and "hunter2" not in text


def test_no_shell_is_involved(ready):
    root, _ = ready
    result = run_gates(root, [gate("import sys; print(sys.argv[1])")
                              | {"argv": [*py("import sys; print(sys.argv[1])"), "$(id); ls"]}],
                       root / "logs")[0]
    assert (root / result["output_ref"]).read_text("utf-8").strip() == "$(id); ls"


@pytest.mark.parametrize(("statuses", "expected"), [
    ([("passed", True)], "passed"), ([("passed", True), ("failed", True)], "failed"),
    ([("passed", True), ("failed", False)], "passed"),
    ([("passed", True), ("blocked", True)], "blocked"),
    ([("passed", True), ("skipped", True)], "blocked"),
    ([("passed", True), ("unverified", True)], "unverified"),
    ([("failed", True), ("blocked", True)], "failed"), ([], "unverified"),
])
def test_overall_status(statuses, expected):
    commands = [{"status": s, "required": r} for s, r in statuses]
    assert overall_status(commands, [], []) == expected


def test_changed_files_since_base_include_commits_and_untracked(project):
    base = revision(project)
    (project / "a.py").write_text("1", encoding="utf-8")
    commit(project)
    (project / "tests").mkdir()
    (project / "tests/tên mới.py").write_text("1", encoding="utf-8")
    files = changed_files(project, base)
    assert files == ["a.py", "tests/tên mới.py"]
    assert changed_tests(files) == ["tests/tên mới.py"]


def test_changed_tests_are_listed_as_a_risk(ready):
    root, configure = ready
    configure(gate())
    (root / "tests").mkdir()
    (root / "tests/test_a.py").write_text("1", encoding="utf-8")
    assert any("test_a.py" in r for r in verify(root, bug())["risks"])


def test_report_is_vietnamese_and_recomputes_status(ready):
    root, configure = ready
    configure(gate("raise SystemExit(1)"))
    verify(root, bug())
    report, folder = latest_report(root)
    report["gate_status"] = "passed"
    (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")
    text = render_report(root)
    assert "KHÔNG ĐẠT" in text and "exit 1" in text and "đã bị sửa" in text


def test_report_detects_an_edited_log(ready):
    root, configure = ready
    configure(gate("print('real')"))
    report = verify(root, bug())
    (root / report["commands"][0]["output_ref"]).write_text("fake", encoding="utf-8")
    assert "đã bị sửa" in render_report(root)


def test_report_without_runs_is_an_error(ready):
    with pytest.raises(NvcError):
        render_report(ready[0])


def test_new_risk_in_an_already_strict_task_still_blocks(ready):
    root, configure = ready
    configure(gate(), gate() | {"id": "sec", "domain": "security"})
    (root / "migrations").mkdir()
    (root / "migrations/002_drop.sql").write_text("DROP TABLE users;", encoding="utf-8")
    report = verify(root, route("Sửa lỗi đăng nhập"))
    assert report["gate_status"] == "blocked"
    assert "migration" in " ".join(report["blockers"])


def test_approval_does_not_cover_a_different_migration(ready):
    root, configure = ready
    configure(gate())
    (root / "migrations").mkdir()
    (root / "migrations/a.sql").write_text("1", encoding="utf-8")
    task = route("Viết migration thêm cột", paths=["migrations/a.sql"])
    approval.record(root, approval.task_fingerprint(task))
    assert verify(root, task)["gate_status"] == "passed"
    (root / "migrations/b.sql").write_text("1", encoding="utf-8")
    report = verify(root, task)
    assert report["gate_status"] == "blocked" and "migrations/b.sql" in " ".join(report["blockers"])


def test_old_pass_is_not_reported_for_changed_code(ready):
    root, configure = ready
    configure(gate())
    (root / "a.txt").write_text("1", encoding="utf-8")
    task = bug()
    task["base_revision"] = revision(root)
    verify(root, task)
    assert current_status(root) == "passed"
    commit(root)
    assert current_status(root) == "passed"  # same content, now committed
    (root / "a.txt").write_text("2", encoding="utf-8")
    assert current_status(root) == "unverified"
    assert "sau lần kiểm tra" in render_report(root) and "ĐẠT\n" not in render_report(root)


def test_gate_that_deletes_the_evidence_folder_does_not_crash(ready):
    root, configure = ready
    target = str(root / HOME / "evidence")
    configure(gate(f"import shutil; shutil.rmtree({target!r})"))
    assert verify(root, bug())["commands"][0]["exit_code"] == 0


def test_interrupt_kills_the_running_gate(ready, tmp_path, monkeypatch):
    root, _ = ready
    marker = tmp_path / "late"

    def interrupted(self, timeout=None):
        monkeypatch.undo()
        raise KeyboardInterrupt
    monkeypatch.setattr("subprocess.Popen.wait", interrupted)
    code = f"import time; time.sleep(1.5); open({str(marker)!r}, 'w')"
    with pytest.raises(KeyboardInterrupt):
        run_gates(root, [gate(code)], root / "logs")
    time.sleep(2)
    assert not marker.exists()


def test_new_risk_that_needs_no_approval_still_requires_rerouting(ready):
    root, configure = ready
    configure(gate(), gate() | {"id": "sec", "domain": "security"})
    (root / "src").mkdir()
    (root / "src/PaymentService.ts").write_text("1", encoding="utf-8")
    report = verify(root, route("Sửa lỗi đăng nhập"))
    assert report["gate_status"] == "blocked" and "payment" in " ".join(report["blockers"])
