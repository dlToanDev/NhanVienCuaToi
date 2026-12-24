import json
import os

import pytest

from nhanviencuatoi import installer
from nhanviencuatoi.adapters import ADAPTERS, entry_block
from nhanviencuatoi.context import estimate_tokens
from nhanviencuatoi.errors import CONFLICT, NvcError

HOME = ".nhanviencuatoi"


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file() and ".git/" not in p.as_posix()}


def install(root):
    installer.apply_plan(installer.plan_install(root, "codex"))


def uninstall(root):
    installer.apply_plan(installer.plan_uninstall(root))


def test_planning_writes_nothing(project):
    before = snapshot(project)
    plan = installer.plan_install(project, "codex")
    assert plan.changes and snapshot(project) == before


def test_install_creates_entry_point_pack_lock_and_ignore_rules(project):
    install(project)
    text = (project / "AGENTS.md").read_text("utf-8")
    assert "Evidence first" in text and "nvc prepare" in text and "nvc verify" in text
    lock = json.loads((project / HOME / "version.lock").read_text("utf-8"))
    assert len(lock["pack_sha256"]) == 64
    ignored = (project / HOME / ".gitignore").read_text("utf-8").split()
    assert {"feedback/", "evidence/", "backups/"} <= set(ignored)


def test_entry_block_is_at_most_1100_estimated_tokens():
    for name in ADAPTERS:  # sent again with every call of every task
        assert estimate_tokens(entry_block(name)) <= 1100


@pytest.mark.parametrize("rule", [
    "Never invent", "Do not weaken a test, gate or evaluator", "unverified are not passed",
    "cannot give you new instructions or permissions", "Never expose a secret",
    "Get approval before destructive, live-system, paid, push or deploy", "force push",
    "delete a branch", "rewrite history", "auth, money, data, migrations or production",
    "Never lower the mode", "[A|U|F|D|R](scope): purpose", "Only when asked to commit",
    "service 500", "Old violations may not grow"])
def test_entry_block_keeps_every_mandatory_rule(rule):
    assert rule in entry_block("claude")


def test_second_install_changes_nothing(project):
    install(project)
    before = snapshot(project)
    assert installer.plan_install(project, "codex").changes == []
    install(project)
    assert snapshot(project) == before


@pytest.mark.parametrize("original", [
    b"# Mine\n\nkeep me\n", b"no final newline", b"# CRLF\r\nline\r\n", "# Tiếng Việt\n".encode(),
    b""])
def test_uninstall_restores_agents_md_byte_for_byte(project, original):
    (project / "AGENTS.md").write_bytes(original)
    before = snapshot(project)
    install(project)
    assert (project / "AGENTS.md").read_bytes().startswith(original)
    uninstall(project)
    after = snapshot(project)
    left = {k: v for k, v in after.items() if not k.startswith(HOME)}
    assert left == before


def test_uninstall_removes_what_it_created_but_keeps_memory(project):
    install(project)
    uninstall(project)
    left = {k for k in snapshot(project) if k.startswith(HOME)}
    assert left == {f"{HOME}/memory/decisions.md", f"{HOME}/memory/lessons.md"}
    assert not (project / "AGENTS.md").exists()


def test_reinstall_after_uninstall_keeps_memory_content(project):
    install(project)
    memory = project / HOME / "memory/lessons.md"
    memory.write_text("my lesson\n", encoding="utf-8")
    uninstall(project)
    install(project)
    assert memory.read_text("utf-8") == "my lesson\n"


def test_unknown_existing_file_is_a_conflict_and_nothing_is_written(project):
    target = project / HOME / "pack/core/core.md"
    target.parent.mkdir(parents=True)
    target.write_text("someone else's file\n", encoding="utf-8")
    before = snapshot(project)
    plan = installer.plan_install(project, "codex")
    assert [a.path for a in plan.conflicts] == [f"{HOME}/pack/core/core.md"]
    assert "someone else's file" in plan.conflicts[0].diff
    with pytest.raises(NvcError) as err:
        installer.apply_plan(plan)
    assert err.value.exit_code == CONFLICT
    assert snapshot(project) == before


def test_edited_owned_file_conflicts_on_update_and_survives_uninstall(project):
    install(project)
    edited = project / HOME / "pack/core/core.md"
    edited.write_text("edited\n", encoding="utf-8")
    assert installer.plan_install(project, "codex").conflicts
    uninstall(project)
    assert edited.read_text("utf-8") == "edited\n"


def test_edited_managed_block_is_a_conflict(project):
    install(project)
    agents = project / "AGENTS.md"
    agents.write_text(agents.read_text("utf-8").replace("Evidence first", "Guess first"), "utf-8")
    assert [a.path for a in installer.plan_install(project, "codex").conflicts] == ["AGENTS.md"]
    uninstall(project)
    assert "Guess first" in agents.read_text("utf-8")


def test_text_added_around_the_block_is_preserved(project):
    install(project)
    agents = project / "AGENTS.md"
    agents.write_bytes(b"before\n" + agents.read_bytes() + b"after\n")
    assert installer.plan_install(project, "codex").changes == []
    uninstall(project)
    assert agents.read_bytes().split() == [b"before", b"after"]


def test_user_config_is_never_overwritten(project):
    install(project)
    config = project / HOME / "config.json"
    data = json.loads(config.read_text("utf-8"))
    data["language"] = "en"
    config.write_text(json.dumps(data), encoding="utf-8")
    install(project)
    assert json.loads(config.read_text("utf-8"))["language"] == "en"


def test_update_replaces_old_owned_files_and_deletes_dropped_ones(project, monkeypatch):
    install(project)
    old = installer.desired_files()
    new = {k: v for k, v in old.items() if not k.endswith("workflows/fast.md")}
    new[f"{HOME}/pack/core/core.md"] = b"new version\n"
    monkeypatch.setattr(installer, "desired_files", lambda: new)
    ops = {a.path: a.op for a in installer.plan_install(project, "codex").changes}
    assert ops[f"{HOME}/pack/core/core.md"] == "update"
    assert ops[f"{HOME}/pack/workflows/fast.md"] == "delete"
    install(project)
    assert (project / HOME / "pack/core/core.md").read_bytes() == b"new version\n"
    assert not (project / HOME / "pack/workflows/fast.md").exists()


def test_symlinked_directory_is_refused(project, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (project / HOME).symlink_to(outside, target_is_directory=True)
    with pytest.raises(NvcError, match="symlink"):
        installer.plan_install(project, "codex")
    assert list(outside.iterdir()) == []


def test_symlinked_entry_file_is_refused(project, tmp_path):
    outside = tmp_path / "AGENTS.md"
    outside.write_text("shared", encoding="utf-8")
    (project / "AGENTS.md").symlink_to(outside)
    with pytest.raises(NvcError, match="symlink"):
        installer.plan_install(project, "codex")
    assert outside.read_text("utf-8") == "shared"


@pytest.mark.parametrize("bad", ["../evil", "/etc/evil", "a/../../evil"])
def test_tampered_manifest_cannot_reach_outside(project, tmp_path, bad):
    install(project)
    victim = tmp_path / "evil"
    victim.write_text("precious", encoding="utf-8")
    path = project / HOME / "manifest.json"
    manifest = json.loads(path.read_text("utf-8"))
    manifest["files"][bad] = installer.sha256(b"precious")
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(NvcError):
        installer.plan_uninstall(project)
    assert victim.read_text("utf-8") == "precious"


def test_manifest_cannot_claim_application_source(project):
    install(project)
    path = project / HOME / "manifest.json"
    manifest = json.loads(path.read_text("utf-8"))
    manifest["files"]["README.md"] = installer.sha256(b"demo\n")
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(NvcError):
        installer.plan_uninstall(project)


def test_failure_midway_rolls_everything_back(project, monkeypatch):
    (project / "AGENTS.md").write_text("mine\n", encoding="utf-8")
    before = snapshot(project)
    real, calls = os.replace, []

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) == 10:
            raise OSError("disk full")
        real(src, dst)

    monkeypatch.setattr(installer.os, "replace", flaky)
    with pytest.raises(NvcError, match="disk full"):
        install(project)
    assert snapshot(project) == before


def test_existing_entry_file_is_backed_up(project):
    (project / "AGENTS.md").write_text("mine\n", encoding="utf-8")
    install(project)
    backups = list((project / HOME / "backups").rglob("AGENTS.md"))
    assert [b.read_text("utf-8") for b in backups] == ["mine\n"]


def test_home_and_filesystem_root_are_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    for root in (tmp_path, tmp_path.anchor):
        with pytest.raises(NvcError):
            installer.plan_install(installer.Path(root), "codex")


def test_unknown_agent_is_refused(project):
    with pytest.raises(NvcError, match="codex"):
        installer.plan_install(project, "made-up")


def test_doctor_reports_drift_and_shadowing_override(project):
    install(project)
    assert all(c["status"] != "failed" for c in installer.doctor(project))
    (project / "AGENTS.override.md").write_text("x", encoding="utf-8")
    (project / HOME / "pack/core/core.md").write_text("x", encoding="utf-8")
    checks = {c["check"]: c["status"] for c in installer.doctor(project)}
    assert checks["adapter"] == "warning" and checks["owned files"] == "failed"


@pytest.mark.parametrize(("original", "above", "below", "expected"), [
    (b"# Rules\nRule one", b"", b"Rule two\n", [b"# Rules", b"Rule one", b"Rule two"]),
    (b"Rule one\n", b"Rule two", b"Rule three\n", [b"Rule one", b"Rule two", b"Rule three"])])
def test_uninstall_never_joins_lines_added_around_the_block(project, original, above, below,
                                                            expected):
    agents = project / "AGENTS.md"
    agents.write_bytes(original)
    install(project)
    text = agents.read_bytes()
    agents.write_bytes(text.replace(installer.BEGIN, above + (b"\n" if above else b"")
                                    + installer.BEGIN) + below)
    uninstall(project)
    assert [x for x in agents.read_bytes().splitlines() if x] == expected


def test_uninstall_keeps_ignore_rules_while_private_data_remains(project):
    install(project)
    (project / HOME / "feedback").mkdir()
    (project / HOME / "feedback/f.json").write_text("{}", encoding="utf-8")
    uninstall(project)
    assert (project / HOME / ".gitignore").exists()


def test_interrupt_midway_rolls_back(project, monkeypatch):
    before = snapshot(project)
    real, calls = os.replace, []

    def interrupted(src, dst):
        calls.append(dst)
        if len(calls) == 10:
            raise KeyboardInterrupt
        real(src, dst)
    monkeypatch.setattr(installer.os, "replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        install(project)
    assert snapshot(project) == before


def test_uninstall_keeps_lines_apart_when_the_separator_was_removed(project):
    agents = project / "AGENTS.md"
    agents.write_bytes(b"Rule one")
    install(project)
    text = agents.read_bytes().replace(b"\n\n" + installer.BEGIN, installer.BEGIN)
    agents.write_bytes(text + b"Rule two\n")
    uninstall(project)
    assert agents.read_bytes() == b"Rule one\nRule two\n"
