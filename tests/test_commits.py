import pytest
from conftest import commit, git

from nhanviencuatoi.cli import main
from nhanviencuatoi.errors import NvcError
from nhanviencuatoi.governance.commits import check_message, check_range


def errors(message):
    return [f["message"] for f in check_message(message) if f["severity"] == "error"]


def warnings(message):
    return [f["message"] for f in check_message(message) if f["severity"] == "warning"]


@pytest.mark.parametrize(
    "title",
    [
        "[A](vote): add ballot export",
        "[U](api/orders): simplify paging",
        "[F](vote): prevent self-voting",
        "[D](legacy-ui): delete unused banner",
        "[R](vote): revert ballot export",
    ],
)
def test_the_five_types_are_accepted(title):
    assert errors(title) == []


@pytest.mark.parametrize(
    "title",
    [
        "feat: add export",
        "[X](vote): add",
        "[a](vote): add export",
        "[A] add export",
        "[A](): add export",
        "[A](vote):",
        "[A](vote):   ",
        "[A](vote) add export",
        "[A](vote):add export",
        "[A] (vote): add export",
        "A(vote): add export",
        " [A](vote): add export",
        "",
        "[A](vo te): add export",
        "[AU](vote): add export",
        'Revert "x"',
        "fixup! [A](vote): add export",
    ],
)
def test_malformed_titles_are_rejected(title):
    assert errors(title)


def test_length_target_and_limit():
    base = "[A](vote): "
    assert warnings(base + "x" * (72 - len(base))) == []
    assert any("72" in w for w in warnings(base + "x" * (73 - len(base))))
    assert errors(base + "x" * (100 - len(base))) == []
    assert any("100" in e for e in errors(base + "x" * (101 - len(base))))


def test_length_counts_characters_not_bytes_or_combining_marks():
    import unicodedata

    title = "[A](vote): " + unicodedata.normalize("NFD", "ế" * 61)
    assert not any("72" in w for w in warnings(title))


def test_unicode_is_accepted_but_english_is_recommended():
    assert errors("[A](vote): thêm nút xuất phiếu") == []
    assert any("English" in w for w in warnings("[A](vote): thêm nút xuất phiếu"))


@pytest.mark.parametrize("bad", ["\u202e", "\u200b", "\x07"])
def test_invisible_characters_are_rejected(bad):
    assert errors(f"[A](vote): add {bad}export")


@pytest.mark.parametrize("purpose", ["add export; clean css", "add import and export",
                                     "remove parser and update callers",
                                     "rename field and fix imports",
                                     "fix rounding and add regression test",
                                     "fix rounding and add a test", "add tests and fix typos",
                                     "add search and fixed header"])
def test_titles_that_may_have_one_reason_only_warn(purpose):
    assert errors(f"[A](vote): {purpose}") == []
    assert any("one reason" in w for w in warnings(f"[A](vote): {purpose}"))


@pytest.mark.parametrize("purpose", ["add export and fix login", "Fix login & add export",
                                     "fix login; add export", "add export, and fix login"])
def test_a_title_that_names_a_feature_and_a_fix_is_refused(purpose):
    assert any("two commits" in e for e in errors(f"[A](vote): {purpose}"))


def test_a_mixed_title_already_in_history_only_warns(project):
    """It cannot be changed without rewriting history."""
    commit(project, "[A](x): add export and fix login")
    found = check_range(project, "HEAD~1..HEAD")["findings"]
    assert [f["severity"] for f in found if f["rule"] == "commit-reason"] == ["warning"]


def test_body_needs_a_blank_line_and_comments_are_ignored():
    assert errors("[A](vote): add export\nwhy")
    assert errors("# git comment\n[A](vote): add export\n\nwhy\n# more") == []


def test_revert_should_name_the_commit():
    assert warnings("[R](vote): revert export")
    assert warnings("[R](vote): revert export\n\nThis reverts commit 0123abc.") == []


def test_range_reports_each_bad_commit_and_skips_merges(project):
    base = git(project, "rev-parse", "HEAD").strip()
    commit(project, "[A](x): add one")
    git(project, "checkout", "-q", "-b", "side")
    commit(project, "bad title")
    git(project, "checkout", "-q", "main")
    commit(project, "[U](x): update two")
    git(project, "merge", "-q", "--no-ff", "-m", "Merge branch 'side'", "side")
    result = check_range(project, f"{base}..HEAD")
    assert result["checked"] == 3
    assert [f["title"] for f in result["findings"] if f["severity"] == "error"] == ["bad title"]


def test_missing_history_is_an_error_not_a_pass(project, tmp_path):
    commit(project, "[A](x): add one")
    commit(project, "[A](x): add two")
    base = git(project, "rev-parse", "HEAD~2").strip()
    git(tmp_path, "clone", "-q", "--depth", "1", project.as_uri(), "shallow")
    with pytest.raises(NvcError, match="shallow"):
        check_range(tmp_path / "shallow", f"{base}..HEAD")


def test_option_like_range_is_refused(project):
    with pytest.raises(NvcError):
        check_range(project, "--output=x")


def test_cli_exit_codes(project, capsys):
    path = str(project)
    assert main(["commit", "check", "--project", path, "--message", "[A](x): add one"]) == 0
    assert main(["commit", "check", "--project", path, "--message", "feat: x"]) == 1
    assert "[A](scope): purpose" in capsys.readouterr().out


def test_structural_change_needs_docs_or_a_stated_reason(project):
    base = git(project, "rev-parse", "HEAD").strip()
    (project / "src").mkdir()
    (project / "docs").mkdir()
    (project / "docs/architecture.md").write_text("x", encoding="utf-8")
    (project / "src/a.py").write_text("x = 1\n", encoding="utf-8")
    commit(project, "[A](a): add module with docs")
    (project / "src/b.py").write_text("x = 1\n", encoding="utf-8")
    commit(project, "[A](b): add module silently")
    (project / "src/c.py").write_text("x = 1\n", encoding="utf-8")
    commit(project, "[A](c): add helper\n\nDocs: none - internal helper")
    (project / "src/c.py").write_text("x = 2\n", encoding="utf-8")
    commit(project, "[U](c): tune value")
    bad = [
        f["title"]
        for f in check_range(project, f"{base}..HEAD")["findings"]
        if f["rule"] == "docs-sync"
    ]
    assert bad == ["[A](b): add module silently"]


def test_unrelated_history_is_an_error(project):
    git(project, "checkout", "-q", "--orphan", "other")
    commit(project, "[A](x): start again")
    with pytest.raises(NvcError, match="unrelated"):
        check_range(project, "main..other")
