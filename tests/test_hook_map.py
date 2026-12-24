"""The commit hook keeps the project map in step, from staged content only. Real git."""

import json

import pytest
from conftest import commit, git
from govproject import lines, put
from test_hooks import attempt

from nhanviencuatoi.cli import main
from nhanviencuatoi.governance import hooks
from nhanviencuatoi.mapping.graph import GRAPH

DOCS = "\n\nDocs: none - fixture"
MESSAGE = "[A](a): add module" + DOCS


@pytest.fixture
def mapped(project):
    put(project, "src/old.ts", lines(3))
    main(["init", "--project", str(project)])
    main(["map", "scan", "--project", str(project)])
    commit(project, "[A](nvc): install tool")
    hooks.install(project)
    return project


def committed_inputs(root, folder=""):
    return set(json.loads(git(root, "show", f"HEAD:{folder}{GRAPH}"))["inputs"])


def status(root):
    return git(root, "status", "--porcelain")


def test_new_and_deleted_files_reach_the_map_in_the_same_commit(mapped):
    put(mapped, "src/new.ts", lines(3))
    git(mapped, "add", "src/new.ts")
    done = attempt(mapped, "commit", "-m", MESSAGE)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "map updated" in done.stdout + done.stderr
    assert committed_inputs(mapped) == {"src/old.ts", "src/new.ts"} and status(mapped) == ""
    git(mapped, "rm", "-q", "src/old.ts")
    assert attempt(mapped, "commit", "-m", "[D](a): remove module" + DOCS).returncode == 0
    assert committed_inputs(mapped) == {"src/new.ts"} and status(mapped) == ""


def test_commit_all_works_too(mapped):
    (mapped / "src/old.ts").unlink()
    assert attempt(mapped, "commit", "-am", "[D](a): remove module" + DOCS).returncode == 0
    assert committed_inputs(mapped) == set() and status(mapped) == ""


def test_unfinished_files_stay_out_of_the_committed_map(mapped):
    put(mapped, "src/draft.ts", lines(3))
    put(mapped, "src/new.ts", "export const staged = 1;\n")
    git(mapped, "add", "src/new.ts")
    put(mapped, "src/new.ts", "export const unstaged = 1;\n")
    assert attempt(mapped, "commit", "-m", MESSAGE).returncode == 0
    assert committed_inputs(mapped) == {"src/old.ts", "src/new.ts"}
    assert "unstaged" in (mapped / "src/new.ts").read_text("utf-8")
    assert git(mapped, "show", "HEAD:src/new.ts") == "export const staged = 1;\n"
    assert "src/draft.ts" in status(mapped)


def test_a_map_refreshed_by_verify_but_not_staged_is_no_obstacle(mapped):
    put(mapped, "src/new.ts", lines(3))
    main(["map", "scan", "--project", str(mapped)])
    git(mapped, "add", "src/new.ts")
    assert attempt(mapped, "commit", "-m", MESSAGE).returncode == 0
    assert status(mapped) == ""


def test_browser_observations_that_are_not_committed_are_kept(mapped):
    path = mapped / GRAPH
    graph = json.loads(path.read_text("utf-8"))
    graph["nodes"][0]["observations"] = [{"route": "/x", "viewport": {"width": 1, "height": 1},
                                       "captured_at": "2026-01-01T00:00:00Z"}]
    path.write_text(json.dumps(graph), encoding="utf-8")
    before = path.read_bytes()
    put(mapped, "src/new.ts", lines(3))
    git(mapped, "add", "src/new.ts")
    done = attempt(mapped, "commit", "-m", MESSAGE)
    assert done.returncode == 0, done.stdout + done.stderr
    assert path.read_bytes() == before
    assert committed_inputs(mapped) == {"src/old.ts", "src/new.ts"}


def test_a_commit_refused_for_another_reason_leaves_the_index_alone(mapped):
    put(mapped, "src/pages/Big.tsx", lines(201))
    git(mapped, "add", "src")
    before = git(mapped, "ls-files", "-s")
    done = attempt(mapped, "commit", "-m", MESSAGE)
    assert done.returncode != 0 and "file-size" in done.stdout + done.stderr
    assert git(mapped, "ls-files", "-s") == before


def test_a_deleted_map_is_not_brought_back(mapped):
    git(mapped, "rm", "-q", GRAPH)
    done = attempt(mapped, "commit", "-m", "[D](map): remove map")
    assert done.returncode != 0 and not (mapped / GRAPH).exists()


def test_a_commit_of_named_paths_is_refused_as_before(mapped):
    """Git builds a temporary index for it; changing that would leave the real one behind."""
    put(mapped, "src/new.ts", lines(3))
    git(mapped, "add", "src/new.ts")
    before = git(mapped, "ls-files", "-s")
    done = attempt(mapped, "commit", "-m", MESSAGE, "--", "src/new.ts")
    assert done.returncode != 0 and "map-stale" in done.stdout + done.stderr
    assert git(mapped, "ls-files", "-s") == before


def test_a_project_in_a_subfolder(project):
    put(project, "app/src/old.ts", lines(3))
    main(["init", "--project", str(project / "app")])
    main(["map", "scan", "--project", str(project / "app")])
    commit(project, "[A](nvc): install tool")
    hooks.install(project / "app")
    put(project, "app/src/new.ts", lines(3))
    git(project, "add", "app/src/new.ts")
    done = attempt(project, "commit", "-m", MESSAGE)
    assert done.returncode == 0, done.stdout + done.stderr
    assert committed_inputs(project, "app/") == {"src/old.ts", "src/new.ts"}
    assert status(project) == ""


def test_an_edited_file_does_not_cause_noise(mapped):
    put(mapped, "src/old.ts", lines(4))
    git(mapped, "add", "src/old.ts")
    done = attempt(mapped, "commit", "-m", "[U](a): extend module")
    assert done.returncode == 0 and "map" not in done.stdout + done.stderr


def test_a_message_refused_after_the_update_can_be_retried(mapped):
    put(mapped, "src/new.ts", lines(3))
    git(mapped, "add", "src/new.ts")
    assert attempt(mapped, "commit", "-m", "wip").returncode != 0
    assert attempt(mapped, "commit", "-m", MESSAGE).returncode == 0
    assert committed_inputs(mapped) == {"src/old.ts", "src/new.ts"} and status(mapped) == ""
