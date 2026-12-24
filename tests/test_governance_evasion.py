"""Ways around the rules found by an independent review, and valid code it saw rejected."""

import json
import sys
import time

import pytest
from conftest import commit, git
from govproject import found, lines, policy, put, run

from nhanviencuatoi.cli import main
from nhanviencuatoi.governance import baseline, hooks, lint
from nhanviencuatoi.governance.commits import check_range
from nhanviencuatoi.paths import HOME

POLICY, BASELINE = f"{HOME}/governance.json", f"{HOME}/governance-baseline.json"


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("NVC_APPROVED_GOVERNANCE", raising=False)


def errors(report):
    return {
        f["rule"]
        for f in report["findings"]
        if f["severity"] == "error" and f["status"] in ("new", "worse")
    }


# -- evasion ------------------------------------------------------------------------------------


def test_nothing_inside_the_project_can_vouch_for_a_file(project):
    main(["init", "--project", str(project)])
    put(project, "src/a.service.ts", lines(900))
    run(project)
    assert not (project / HOME / "cache").exists()


@pytest.mark.parametrize("path", [POLICY, BASELINE])
def test_deleting_then_recreating_a_rule_file_is_loosening(project, path):
    policy(project)
    baseline.create(project)
    commit(project, "[A](x): add rules")
    (project / path).unlink()
    assert "policy-loosened" in errors(run(project))
    commit(project, "[D](x): delete rules")
    put(project, "src/a.service.ts", lines(900))
    if path == POLICY:
        policy(project, limits={"service": 1500})
    else:
        baseline.create(project)
    assert "policy-loosened" in errors(run(project))


def test_an_ignored_policy_is_refused(project):
    policy(project)
    put(project, ".gitignore", f"{HOME}\n")
    assert "policy-loosened" in errors(run(project))


@pytest.mark.parametrize(
    "change",
    [
        {
            "kinds": [
                {"pattern": "src/**", "kind": "source"},
                {"pattern": "src/views/**", "kind": "page"},
            ],
            "branches": {"types": ["feature"]},
        },
        {"branches": {"types": ["feature"]}},
        {
            "kinds": [
                {"pattern": "src/views/**", "kind": "page"},
                {"pattern": "src/**", "kind": "source"},
            ]
        },
    ],
)
def test_reordered_or_removed_rules_are_loosening(project, change):
    policy(
        project,
        branches={"types": ["feature"]},
        kinds=[
            {"pattern": "src/views/**", "kind": "page"},
            {"pattern": "src/**", "kind": "source"},
        ],
    )
    commit(project, "[A](x): add policy")
    policy(project, **change)
    assert "policy-loosened" in errors(run(project))


def test_files_that_cannot_be_measured_are_not_passed(project):
    put(project, "src/big.ts", "export const a = 1; // " + "x" * 5_100_000 + "\n")
    assert "not-measured" in errors(run(project))


@pytest.mark.skipif(sys.platform != "linux", reason="needs a file name that is not UTF-8")
def test_file_names_that_are_not_utf8_are_reported(project):
    with open(bytes(project) + b"/caf\xe9.ts", "w", encoding="utf-8") as stream:
        stream.write(lines(3))
    assert "not-measured" in errors(run(project))


def test_bare_carriage_returns_count_as_lines(project):
    (project / "a.service.ts").write_bytes(lines(501).replace("\n", "\r").encode())
    assert "file-size" in errors(run(project))


def test_unknown_languages_and_unsupported_checks_say_not_run(project):
    for name in ("a.astro", "b.zig2", "c.css", "d.vue"):
        put(project, f"src/{name}", "x\n")
    put(project, "e.py", "print(1)\n")
    policy(project, disabled=["function-size"])
    checks = {(c["check"], c["language"]): c["status"] for c in run(project)["checks"]}
    assert checks["file-size", "astro"] == "PASS" and checks["file-size", ".zig2"] == "NOT_RUN"
    for key in (
        ("dense-lines", "css"),
        ("duplication", "css"),
        ("unused-import", "vue"),
        ("function metrics", "python"),
    ):
        assert checks[key] == "NOT_RUN", key


def test_removing_the_map_or_narrowing_the_scan_is_noticed(project):
    main(["init", "--project", str(project)])
    put(project, "src/a.ts", lines(2))
    main(["map", "scan", "--project", str(project)])
    commit(project, "[A](x): add map")
    config = project / HOME / "config.json"
    before = config.read_text("utf-8")
    config.write_text(json.dumps(json.loads(before) | {"scan": {"include": ["none/**"]}}), "utf-8")
    main(["map", "scan", "--project", str(project)])
    assert "policy-loosened" in errors(run(project))
    config.write_text(before, "utf-8")
    (project / HOME / "maps/graph.json").unlink()
    assert "map-stale" in errors(run(project))


def test_statements_beside_a_loop_header_still_count(project):
    put(project, "src/a.ts", "for (let i = 0; i < 3; i++) { a(); b(); c(); d(); e(); }\n")
    assert "dense-lines" in errors(run(project))


def test_debt_cannot_grow_back_after_it_shrank(project):
    put(project, "src/a.service.ts", lines(900))
    baseline.create(project)
    commit(project, "[A](x): add service")
    put(project, "src/a.service.ts", lines(600))
    commit(project, "[U](x): shrink service")
    put(project, "src/a.service.ts", lines(601))
    assert "file-size" in errors(run(project))


def test_assume_unchanged_does_not_hide_staged_content(project):
    put(project, "src/a.service.ts", lines(3))
    commit(project, "[A](x): add service")
    put(project, "src/a.service.ts", lines(900))
    git(project, "add", "-A")
    git(project, "update-index", "--assume-unchanged", "src/a.service.ts")
    put(project, "src/a.service.ts", lines(3))
    assert "file-size" in errors(run(project, staged=True))


def test_secrets_in_the_middle_of_a_range_are_found(project):
    base = git(project, "rev-parse", "HEAD").strip()
    put(project, "a.txt", "ghp_" + "a1" * 20 + "\n")
    commit(project, "[A](x): add note")
    (project / "a.txt").unlink()
    commit(project, "[D](x): delete note")
    result = check_range(project, f"{base}..HEAD")["findings"]
    assert [f["rule"] for f in result if f["severity"] == "error"] == ["secret"]
    assert "a1a1" not in json.dumps(result)


def test_merges_are_checked_when_they_add_their_own_content(project):
    base = git(project, "rev-parse", "HEAD").strip()
    git(project, "checkout", "-q", "-b", "feature/x-page")
    put(project, "docs/x.md", "x\n")
    commit(project, "[A](x): add page")
    git(project, "checkout", "-q", "main")
    git(project, "merge", "-q", "--no-ff", "--no-commit", "feature/x-page")
    put(project, "src/x.ts", lines(2))
    commit(project, "Merge branch 'feature/x-page'")
    result = check_range(project, f"{base}..HEAD")
    assert result["merges"] == 1 and any(f["severity"] == "error" for f in result["findings"])


def test_a_merge_needs_a_recognisable_title(project):
    base = git(project, "rev-parse", "HEAD").strip()
    git(project, "checkout", "-q", "-b", "feature/x-page")
    commit(project, "[A](x): add page")
    git(project, "checkout", "-q", "main")
    git(project, "merge", "-q", "--no-ff", "-m", "wip whatever", "feature/x-page")
    assert check_range(project, f"{base}..HEAD")["findings"]


def test_commit_hook_reads_what_git_will_store(project, monkeypatch):
    message = project / "msg"
    message.write_text("# wip junk\n[U](readme): edit readme\n", encoding="utf-8")
    monkeypatch.setenv("GIT_EDITOR", ":")  # what git sets when no editor was opened
    assert hooks.check_commit_message(project, message)
    monkeypatch.delenv("GIT_EDITOR")
    assert not hooks.check_commit_message(project, message)


def test_a_policy_change_that_came_from_the_other_side_of_a_merge_is_not_mine(project):
    policy(project)
    commit(project, "[A](x): add policy")
    git(project, "checkout", "-q", "-b", "feature/x-page")
    commit(project, "[A](x): add page")
    git(project, "checkout", "-q", "main")
    policy(project, limits={"service": 600})
    commit(project, "[U](x): raise limit")
    git(project, "checkout", "-q", "feature/x-page")
    git(project, "merge", "-q", "--no-ff", "--no-commit", "main")
    assert "policy-loosened" not in errors(run(project, staged=True))
    policy(project, limits={"service": 700})
    git(project, "add", "-A")
    assert "policy-loosened" in errors(run(project, staged=True))


def test_linters_can_be_approved_in_ci(project, monkeypatch):
    policy(
        project,
        linters=[
            {
                "id": "ruff",
                "format": "ruff",
                "languages": ["python"],
                "argv": [sys.executable, "-c", "print('[]')"],
            }
        ],
    )
    assert run(project)["status"] == "blocked"
    monkeypatch.setenv("NVC_APPROVED_GOVERNANCE", ",".join(lint.fingerprints(project)))
    assert run(project)["status"] == "passed"


def test_a_second_subproject_does_not_replace_the_hooks_of_the_first(project):
    for name in ("a", "b"):
        (project / name).mkdir()
    hooks.install(project / "a")
    before = (project / ".git/hooks/pre-commit").read_bytes()
    with pytest.raises(Exception, match=r"--project 'b'.*exit 1"):
        hooks.install(project / "b")
    assert (project / ".git/hooks/pre-commit").read_bytes() == before


def test_changed_linter_settings_are_pointed_out(project):
    put(project, ".eslintrc.json", "{}\n")
    commit(project, "[A](x): add eslint")
    put(project, ".eslintrc.json", '{"rules": {}}\n')
    assert found(run(project), "linter-config-changed")


# -- valid code ---------------------------------------------------------------------------------


def clean(project):
    report = run(project)
    assert errors(report) == set(), report["findings"]


def test_type_and_lazy_imports_are_not_cycles(project):
    put(project, "src/m1.ts", "import { B } from './m2';\nexport interface A { b: B }\n")
    put(project, "src/m2.ts", "import { A } from './m1';\nexport interface B { a: A }\n")
    put(
        project,
        "src/routes.ts",
        "export const HOME = '/';\nexport const r = () => import('./View');\n",
    )
    put(
        project,
        "src/View.tsx",
        "import { HOME } from './routes';\nexport const V = () => <a href={HOME} />;\n",
    )
    put(project, "pkg/__init__.py", "")
    put(project, "pkg/a.py", "from pkg import b\nprint(b)\n")
    put(project, "pkg/b.py", "def f():\n    from pkg import a\n    return a\n\n\nprint(f)\n")
    clean(project)


def test_names_used_in_unusual_places_are_used(project):
    put(
        project,
        "src/a.tsx",
        "import { Icon } from './i';\nimport { Bar } from './b';\n"
        "export const A = (s: string) => /[//]/.test(s) || Bar(s);\n"
        "export const B = () => <p>and // or <Icon /></p>;\n",
    )
    put(
        project,
        "src/p.jsx",
        "/** @jsx h */\nimport { h } from 'preact';\nexport const P = () => <p />;\n",
    )
    put(
        project,
        "a.py",
        "import os\nimport sys\nfrom typing import TYPE_CHECKING, Union, cast\n"
        "from x import (\n    a,  # noqa: F401\n)\n"
        "if TYPE_CHECKING:\n    from y import Other, Thing\n"
        "__all__: list[str] = ['os']\n__all__ += ['sys']\n"
        "v = cast('Thing', 1)\nw = Union['Other', int]\n",
    )
    clean(project)


def test_byte_order_mark_and_empty_generator_are_valid(project):
    (project / "a.py").write_bytes(b"\xef\xbb\xbfdef f():\n    return\n    yield\n\n\nprint(f())\n")
    clean(project)


def test_very_deep_expressions_do_not_crash(project):
    put(project, "a.py", "x = (" + " + ".join(["1"] * 3000) + ")\n")
    run(project)


def test_renamed_debt_is_followed_after_the_commit(project):
    put(project, "src/a.service.ts", lines(900))
    for one, two in (("m1", "m2"), ("m2", "m1")):
        put(
            project,
            f"src/{one}.ts",
            f"import {{ {two} }} from './{two}';\nexport const {one} = {two};\n",
        )
    baseline.create(project)
    commit(project, "[A](x): add debt")
    git(project, "mv", "src/a.service.ts", "src/b.service.ts")
    git(project, "mv", "src/m1.ts", "src/m3.ts")
    put(project, "src/m2.ts", "import { m1 } from './m3';\nexport const m2 = m1;\n")
    clean(project)
    commit(project, "[U](x): rename files")
    put(project, "src/b.service.ts", lines(900).replace("v5 = 5", "v5 = 6"))
    put(project, "src/m2.ts", "import { m1 } from './m3';\nexport const m2 = m1 + 0;\n")
    clean(project)
    before, after = baseline.update(project)
    assert before == after


def test_line_endings_do_not_make_the_map_stale(project):
    main(["init", "--project", str(project)])
    (project / "a.ts").write_bytes(b"export const a = 1;\r\nexport const b = 2;\r\n")
    main(["map", "scan", "--project", str(project)])
    (project / "a.ts").write_bytes(b"export const a = 1;\nexport const b = 2;\n")
    clean(project)


def test_only_the_projects_own_folder_needs_its_documents(project):
    base = git(project, "rev-parse", "HEAD").strip()
    put(project, "app/readme.txt", "x\n")
    put(project, "other/z.ts", lines(2))
    commit(project, "[A](other): add module")
    assert check_range(project / "app", f"{base}..HEAD")["findings"] == []
    assert check_range(project, f"{base}..HEAD")["findings"]


def test_vite_references_and_workspace_packages_are_resolved(project):
    put(project, "tsconfig.json", '{"files": [], "references": [{"path": "./tsconfig.app.json"}]}')
    put(
        project,
        "tsconfig.app.json",
        '{"compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}}',
    )
    put(project, "src/a.ts", "import { b } from '@/b';\nexport const a = b;\n")
    put(project, "src/b.ts", "import { a } from '@/a';\nexport const b = a;\n")
    for one, two in (("p", "q"), ("q", "p")):
        put(project, f"packages/{one}/package.json", json.dumps({"name": f"@w/{one}"}))
        put(
            project,
            f"packages/{one}/src/index.ts",
            f"import {{ {two} }} from '@w/{two}';\nexport const {one} = {two};\n",
        )
    assert len(found(run(project), "circular-dependency")) == 2


@pytest.mark.parametrize(
    "text",
    ["import {a,\n" * 60_000, "// @ts-ignore\n" * 40_000, "import { a } from 'b';\n" * 20_000],
)
def test_hostile_scripts_stay_fast(project, text):
    from nhanviencuatoi.governance.script_facts import script_facts

    started = time.monotonic()
    script_facts("a.ts", text)
    assert time.monotonic() - started < 4


def test_many_unstaged_files_stay_fast(project):
    for n in range(600):
        put(project, f"src/f{n}.ts", lines(2))
    git(project, "add", "-A")
    for n in range(600):
        put(project, f"src/f{n}.ts", lines(3))
    started = time.monotonic()
    run(project, staged=True)
    assert time.monotonic() - started < 2.5


@pytest.mark.parametrize("unfinished", ["src/a.ts", "src/draft.ts"])
def test_unfinished_work_of_the_owner_does_not_block_a_commit(project, unfinished):
    """Seen in a real agent run: the only way out was to edit the map by hand."""
    main(["init", "--project", str(project)])
    for name in "ab":
        put(project, f"src/{name}.ts", lines(3))
    main(["map", "scan", "--project", str(project)])
    commit(project, "[A](x): add map")
    put(project, unfinished, lines(5))
    put(project, "src/b.ts", lines(4))
    git(project, "add", "src/b.ts")
    assert errors(run(project, staged=True)) == set()
    main(["map", "scan", "--project", str(project)])
    git(project, "add", f"{HOME}/maps/graph.json")
    assert errors(run(project, staged=True)) == set()


def test_added_and_deleted_code_still_needs_a_new_map(project):
    main(["init", "--project", str(project)])
    put(project, "src/a.ts", lines(3))
    main(["map", "scan", "--project", str(project)])
    commit(project, "[A](x): add map")
    put(project, "src/b.ts", lines(3))
    assert "map-stale" in errors(run(project))
    (project / "src/b.ts").unlink()
    (project / "src/a.ts").unlink()
    assert "map-stale" in errors(run(project))
