import json

import pytest
from conftest import commit, git

from nhanviencuatoi.cli import main
from nhanviencuatoi.governance.branches import check_branch, suggest_branch
from nhanviencuatoi.paths import HOME
from nhanviencuatoi.router import route


@pytest.mark.parametrize(
    "name",
    [
        "feature/search-box",
        "fix/login-500",
        "refactor/split-intent-service",
        "docs/setup-guide",
        "hotfix/payment-timeout",
        "release/1.2.0",
        "chore/upgrade-vite",
        "revert/ballot-export",
    ],
)
def test_clear_names_by_task_type_pass(project, name):
    assert check_branch(project, name) == []


@pytest.mark.parametrize(
    "name",
    [
        "my-branch",
        "wip",
        "feature/",
        "Feature/Search",
        "feature/tìm-kiếm",
        "feature/a b",
        "fix/bug",
        "feature/test",
        "feature/x",
        "fix/123",
        "unknown/search-box",
        "feature/a//b",
        "-feature/x",
        "",
    ],
)
def test_unclear_names_fail(project, name):
    assert check_branch(project, name)


def test_long_lived_branches_pass_only_when_the_project_already_has_them(project):
    assert check_branch(project, "main") == []
    assert any("workflow" in p for p in check_branch(project, "develop"))
    git(project, "checkout", "-q", "-b", "develop")
    assert check_branch(project, "develop")  # just created: that is the change to ask about
    commit(project, "[A](x): add one")
    assert check_branch(project, "develop") == []


def test_existing_prefix_and_ticket_conventions_are_respected(project):
    for name in ("feat/one-thing", "feat/two-things", "SHOP-12-cart", "SHOP-13-pay"):
        git(project, "branch", name)
    assert check_branch(project, "feat/three-things") == []
    assert check_branch(project, "SHOP-14-refund-page") == []
    assert suggest_branch(project, route("Thêm ô tìm kiếm sản phẩm")).startswith("feat/")


def test_a_single_odd_branch_is_not_a_convention(project):
    git(project, "branch", "stuff/one-thing")
    assert check_branch(project, "stuff/two-things")


def test_policy_can_name_the_types(project):
    path = project / HOME / "governance.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"schema_version": 1, "branches": {"types": ["topic"]}}), "utf-8")
    assert check_branch(project, "topic/search-box") == []
    assert check_branch(project, "feature/search-box")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Sửa API sản phẩm trả lỗi 500", "fix/sua-api-san-pham-tra-loi-500"),
        ("Thêm ô tìm kiếm sản phẩm", "feature/them-o-tim-kiem-san-pham"),
        ("Refactor toàn bộ module báo cáo", "refactor/toan-bo-module-bao-cao"),
    ],
)
def test_suggestion_follows_the_task_and_is_valid(project, text, expected):
    name = suggest_branch(project, route(text))
    assert name == expected and check_branch(project, name) == []


def test_suggesting_never_creates_a_branch(project, capsys):
    before = git(project, "branch", "--all")
    assert main(["branch", "suggest", "--project", str(project), "--task", "Thêm ô tìm kiếm"]) == 0
    assert "feature/them-o-tim-kiem" in capsys.readouterr().out
    assert git(project, "branch", "--all") == before


def test_cli_checks_the_current_branch(project):
    path = str(project)
    assert main(["branch", "check", "--project", path]) == 0
    git(project, "checkout", "-q", "-b", "stuff")
    assert main(["branch", "check", "--project", path]) == 1
    assert main(["branch", "check", "--project", path, "--name", "fix/login-500"]) == 0
    git(project, "checkout", "-q", "--detach")
    assert main(["branch", "check", "--project", path]) == 3


def test_verify_checks_new_commits_and_the_branch(project, tmp_path, monkeypatch):
    from nhanviencuatoi.gates.evidence import verify

    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    main(["init", "--project", str(project)])
    commit(project, "[A](nvc): install tool")
    task = route("Fix typo in the footer") | {
        "base_revision": git(project, "rev-parse", "HEAD").strip()
    }

    def governance():
        report = verify(project, task)
        return next(c["status"] for c in report["commands"] if c["gate"] == "governance")

    assert governance() == "passed"
    git(project, "checkout", "-q", "-b", "stuff")
    assert governance() == "failed"
    git(project, "checkout", "-q", "-b", "fix/footer-typo")
    assert governance() == "passed"
    commit(project, "fix typo")
    assert governance() == "failed"


def test_the_first_branch_of_an_empty_repository_is_fine(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    assert check_branch(tmp_path, "main") == []
    assert check_branch(tmp_path, "develop")


def test_other_shared_branches_and_flat_names_are_a_convention_too(project):
    for name in ("qa", "cart-page", "login-form", "order-list"):
        git(project, "checkout", "-q", "-b", name, "main")
        commit(project, "[A](x): add one")
    assert check_branch(project, "qa") == []
    assert check_branch(project, "refund-page") == []
    assert check_branch(project, "stuff") and check_branch(project, "uat")


def test_verify_notices_rewritten_history_and_unchecked_commits(project, tmp_path, monkeypatch):
    from nhanviencuatoi.gates.evidence import verify
    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    main(["init", "--project", str(project)])
    commit(project, "[A](nvc): install tool")
    commit(project, "[A](x): add two")
    task = route("Fix typo in the footer") | {
        "base_revision": git(project, "rev-parse", "HEAD").strip()}

    def governance(task):
        return next(c for c in verify(project, task)["commands"] if c["gate"] == "governance")

    git(project, "reset", "-q", "--hard", "HEAD~1")
    commit(project, "[A](x): add other")
    assert governance(task)["status"] == "failed" and "rewritten" in governance(task)["reason"]
    commit(project, "wip")
    assert governance(task | {"base_revision": None})["status"] == "failed"
    current = task | {"base_revision": git(project, "rev-parse", "HEAD").strip()}
    git(project, "checkout", "-q", "--detach")
    assert governance(current)["status"] == "blocked"
