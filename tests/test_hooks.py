import json
import os
import subprocess

import pytest
from conftest import commit, git

from nhanviencuatoi.cli import main
from nhanviencuatoi.errors import CONFLICT, NvcError
from nhanviencuatoi.governance import hooks

NAMES = ["commit-msg", "pre-commit", "pre-push", "pre-rebase"]


def attempt(root, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def files(root):
    return sorted(p.name for p in (root / ".git/hooks").iterdir() if not p.name.endswith(".sample"))


def test_dry_run_writes_nothing(project, capsys):
    assert main(["hooks", "install", "--dry-run", "--project", str(project)]) == 0
    assert "commit-msg" in capsys.readouterr().out and files(project) == []


def test_real_git_enforces_message_and_size(project):
    hooks.install(project)
    (project / "a.txt").write_text("1", encoding="utf-8")
    git(project, "add", "-A")
    bad = attempt(project, "commit", "-m", "feat: add a")
    assert bad.returncode != 0 and "[A](scope): purpose" in bad.stdout + bad.stderr
    assert attempt(project, "commit", "-m", "[A](a): add a file").returncode == 0
    (project / "src/pages").mkdir(parents=True)
    (project / "src/pages/Home.tsx").write_text("x;\n" * 201, encoding="utf-8")
    git(project, "add", "-A")
    big = attempt(project, "commit", "-m", "[A](home): add page\n\nDocs: none - fixture")
    assert big.returncode != 0 and "201" in big.stdout + big.stderr


def test_a_feature_and_a_fix_in_one_commit_are_refused_and_stay_staged(project):
    hooks.install(project)
    (project / "a.txt").write_text("1", encoding="utf-8")
    git(project, "add", "-A")
    bad = attempt(project, "commit", "-m", "[A](a): add export and fix login")
    assert bad.returncode != 0 and "two commits" in bad.stdout + bad.stderr
    assert git(project, "status", "--porcelain").strip() == "A  a.txt"


def test_push_hook_checks_messages_and_refuses_rewritten_history(project, tmp_path):
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(project, "remote", "add", "origin", str(remote))
    git(project, "push", "-q", "origin", "main")
    hooks.install(project)
    git(project, "commit", "-q", "--no-verify", "--allow-empty", "-m", "sneaky")
    refused = attempt(project, "push", "origin", "main")
    assert refused.returncode != 0 and "sneaky" in refused.stdout + refused.stderr
    git(project, "reset", "-q", "--hard", "HEAD~1")
    assert attempt(project, "commit", "--allow-empty", "-m", "[A](x): add one").returncode == 0
    assert attempt(project, "push", "origin", "main").returncode == 0
    git(project, "reset", "-q", "--hard", "HEAD~1")
    assert attempt(project, "commit", "--allow-empty", "-m", "[A](x): add other").returncode == 0
    forced = attempt(project, "push", "--force", "origin", "main")
    assert forced.returncode != 0 and "rewrite" in forced.stdout + forced.stderr


def pushed(project, tmp_path):
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(project, "remote", "add", "origin", str(remote))
    git(project, "push", "-q", "origin", "main")
    hooks.install(project)


def test_push_hook_refuses_deletion_unclear_names_and_new_workflow_branches(project, tmp_path):
    pushed(project, tmp_path)
    for name in ("stuff", "develop"):
        git(project, "branch", name)
        assert attempt(project, "push", "origin", name).returncode != 0
    git(project, "branch", "fix/login-500")
    assert attempt(project, "push", "origin", "fix/login-500").returncode == 0
    refused = attempt(project, "push", "origin", "--delete", "fix/login-500")
    assert refused.returncode != 0 and "delete" in refused.stdout + refused.stderr


def test_rebase_of_published_commits_is_refused(project, tmp_path):
    pushed(project, tmp_path)
    git(project, "checkout", "-q", "-b", "fix/login-500")
    (project / "a.txt").write_text("1", encoding="utf-8")
    git(project, "add", "-A")
    assert attempt(project, "commit", "-m", "[F](login): handle timeout").returncode == 0
    git(project, "checkout", "-q", "main")
    assert attempt(project, "commit", "--allow-empty", "-m", "[A](x): add one").returncode == 0
    git(project, "checkout", "-q", "fix/login-500")
    assert attempt(project, "rebase", "main").returncode == 0
    assert attempt(project, "push", "origin", "fix/login-500").returncode == 0
    git(project, "checkout", "-q", "main")
    assert attempt(project, "commit", "--allow-empty", "-m", "[A](x): add two").returncode == 0
    refused = attempt(project, "rebase", "main", "fix/login-500")
    assert refused.returncode != 0 and "published" in refused.stdout + refused.stderr


def test_existing_hook_is_preserved_and_nothing_is_installed(project):
    mine = project / ".git/hooks/pre-commit"
    mine.write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
    with pytest.raises(NvcError) as err:
        hooks.install(project)
    assert err.value.exit_code == CONFLICT and "--project '.' pre-commit" in str(err.value)
    assert files(project) == ["pre-commit"] and "echo mine" in mine.read_text("utf-8")


def test_custom_hooks_path_is_not_touched(project):
    (project / ".husky").mkdir()
    git(project, "config", "core.hooksPath", ".husky")
    with pytest.raises(NvcError, match="hooksPath"):
        hooks.install(project)
    assert list((project / ".husky").iterdir()) == [] and files(project) == []


def test_install_is_idempotent_and_uninstall_removes_only_unchanged_files(project):
    hooks.install(project)
    hooks.install(project)
    assert files(project) == NAMES
    edited = project / ".git/hooks/pre-push"
    edited.write_text(edited.read_text("utf-8") + "echo extra\n", encoding="utf-8")
    with pytest.raises(NvcError):
        hooks.install(project)
    hooks.uninstall(project)
    assert files(project) == ["pre-push"]


def test_hooks_do_not_disturb_unstaged_work(project):
    hooks.install(project)
    (project / "a.txt").write_text("1", encoding="utf-8")
    git(project, "add", "a.txt")
    (project / "a.txt").write_text("2", encoding="utf-8")
    (project / "b.txt").write_text("untracked", encoding="utf-8")
    assert attempt(project, "commit", "-m", "[A](a): add a file").returncode == 0
    assert (project / "a.txt").read_text("utf-8") == "2" and (project / "b.txt").exists()


def test_not_a_repository(tmp_path):
    with pytest.raises(NvcError, match="git"):
        hooks.install(tmp_path)


def test_ci_template_is_valid_and_uses_full_history(capsys):
    assert main(["ci", "print", "--install", "pip install nvc"]) == 0
    text = capsys.readouterr().out
    for part in (
        "fetch-depth: 0",
        "nvc commit check --range",
        "nvc lint --base",
        "nvc branch check",
        "pip install nvc",
    ):
        assert part in text


def test_ci_template_refuses_a_multiline_install():
    assert main(["ci", "print", "--install", "x\n      - run: evil"]) == 2


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bit")
def test_hooks_are_executable(project):
    hooks.install(project)
    assert all(os.access(project / ".git/hooks" / n, os.X_OK) for n in NAMES)


def test_verify_includes_governance(project, tmp_path, monkeypatch):
    from nhanviencuatoi.gates.evidence import verify
    from nhanviencuatoi.router import route

    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    main(["init", "--project", str(project)])
    commit(project, "[A](x): add tool")
    task = route("Fix typo in the footer")
    clean = verify(project, task)
    assert [c["status"] for c in clean["commands"] if c["gate"] == "governance"] == ["passed"]
    assert clean["gate_status"] == "unverified"  # governance alone does not prove behaviour
    (project / "src/pages").mkdir(parents=True)
    (project / "src/pages/Home.tsx").write_text("x;\n" * 201, encoding="utf-8")
    report = verify(project, task)
    assert report["gate_status"] == "failed"
    entry = next(c for c in report["commands"] if c["gate"] == "governance")
    assert json.loads((project / entry["output_ref"]).read_text("utf-8"))["status"] == "failed"
