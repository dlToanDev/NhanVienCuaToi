"""Opt-in Git hooks. Existing hooks and custom hook folders are never touched."""

import os
import sys
from collections.abc import Iterable
from pathlib import Path

from ..errors import CONFLICT, NvcError
from ..gitinfo import git, published
from ..hashing import sha256
from ..installer import write_atomic
from ..mapping.graph import GRAPH
from .branches import check_branch, current_branch, is_long_lived
from .commits import (
    check_documents,
    check_merge,
    check_message,
    check_range,
    check_revisions,
    merge_states,
    staged_states,
)
from .lint import Report, Scope, run
from .map_update import only_the_map_is_stale, update_staged_map

NAMES = ("commit-msg", "pre-commit", "pre-push", "pre-rebase")
_MARK = "# nhanviencuatoi hook "


def _body(name: str, project: str) -> str:
    python = Path(sys.executable).as_posix().replace("'", "'\\''")
    place = project.replace("'", "'\\''")
    return (f"# Remove with: nvc hooks uninstall\n"
            f"exec '{python}' -P -m nhanviencuatoi.cli hooks run --project '{place}' {name} "
            f'-- "$@"\n')


def _script(name: str, project: str) -> bytes:
    body = _body(name, project)
    return f"#!/bin/sh\n{_MARK}{sha256(body.encode())}\n{body}".encode()


def _place(project: str) -> bytes:
    return ("--project '" + project.replace("'", "'\\''") + "' ").encode()


def _is_ours(content: bytes) -> bool:
    """Written by us and unchanged since: the second line holds the digest of the rest."""
    parts = content.decode("utf-8", "replace").split("\n", 2)
    return (len(parts) == 3 and parts[1].startswith(_MARK)
            and parts[1].removeprefix(_MARK) == sha256(parts[2].encode()))


def _folder(root: Path) -> tuple[Path, str]:
    top = git(root, "rev-parse", "--show-toplevel")
    place = git(root, "rev-parse", "--git-path", "hooks")
    if top is None or place is None:
        raise NvcError("hooks need a git repository")
    inside = (git(root, "rev-parse", "--show-prefix") or "").strip().rstrip("/")
    return (root / place.strip()).resolve(), inside or "."


def _chain(name: str, project: str) -> str:
    place = project.replace("'", "'\\''")
    return f"nvc hooks run --project '{place}' {name} -- \"$@\" || exit 1"


def _lines(names: Iterable[str], project: str) -> str:
    return "\n".join(f"  {n}: {_chain(n, project)}" for n in names)


def plan(root: Path) -> list[tuple[Path, bytes]]:
    """Files to write. Raises when anything that is not ours is in the way."""
    folder, project = _folder(root)
    custom = git(root, "config", "--get", "core.hooksPath")
    if custom:
        raise NvcError(f"core.hooksPath is {custom.strip()}, managed by another tool. Add these "
                       "lines to its hooks:\n" + _lines(NAMES, project),
                       CONFLICT)
    writes, foreign = [], []
    for name in NAMES:
        path, wanted = folder / name, _script(name, project)
        if path.is_symlink() or path.exists():
            current = path.read_bytes() if path.is_file() else b""
            if current == wanted:
                continue
            other = _place(project) not in current  # a hook for another folder of this repo
            if path.is_symlink() or not _is_ours(current) or other:
                foreign.append(name)
                continue
        writes.append((path, wanted))
    if foreign:
        raise NvcError("nothing was installed; these hooks exist and stay as they are. Add to "
                       "each:\n" + _lines(foreign, project), CONFLICT)
    return writes


def install(root: Path) -> list[Path]:
    writes = plan(root)
    for path, content in writes:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, content)
        path.chmod(0o755)
    return [p for p, _ in writes]


def installed(root: Path) -> list[Path]:
    if git(root, "rev-parse", "--git-dir") is None:
        return []
    folder, _ = _folder(root)
    return [p for n in NAMES if (p := folder / n).is_file() and not p.is_symlink()
            and _is_ours(p.read_bytes())]


def uninstall(root: Path) -> list[Path]:
    removed = installed(root)
    for path in removed:
        path.unlink()
    return removed


# -- what each hook checks -----------------------------------------------------------------------

def anchor_git_environment() -> None:
    """Git gives hooks relative paths; make them survive a change of directory."""
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
        if value := os.environ.get(name):
            os.environ[name] = os.path.abspath(value)


def check_commit_message(root: Path, file: Path) -> list[str]:
    message = file.read_text("utf-8", "replace")
    if git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD"):
        return [i["message"] for i in check_merge(message, merge_states(root))]
    edited = os.environ.get("GIT_EDITOR") != ":"  # with -m or -F git keeps lines that start with #
    found = check_message(message, edited) + check_documents(staged_states(root), message)
    for item in found:
        if item["severity"] == "warning":
            print(f"warning  {item['message']}")
    return [i["message"] for i in found if i["severity"] == "error"]


def check_push(root: Path, lines: list[str]) -> list[str]:
    problems = []
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or not fields[2].startswith("refs/heads/"):
            continue
        _, local, target, remote = fields
        name = target.removeprefix("refs/heads/")
        if not int(local, 16):
            problems.append(f"{name}: refusing to delete a remote branch; a person must decide")
            continue
        if int(remote, 16):
            if git(root, "merge-base", "--is-ancestor", remote, local) is None:
                problems.append(f"{name}: this push would rewrite or drop published commits, or "
                                "the remote moved; fetch first, never force")
                continue
            result = check_range(root, f"{remote}..{local}")
        else:
            problems += [f"{name}: {p}" for p in _new_branch(root, name)]
            fresh = git(root, "rev-list", local, "--not", "--remotes") or ""
            result = check_revisions(root, fresh.split())
        problems += [f"{f['commit']} {f['title']}: {f['message']}" for f in result["findings"]
                     if f["severity"] == "error"]
    return problems


def _new_branch(root: Path, name: str) -> list[str]:
    """A long-lived branch that is new to a remote with history changes the workflow."""
    remote = (git(root, "for-each-ref", "--format=%(refname)", "refs/remotes") or "").split()
    problems = check_branch(root, name)
    if not problems and remote and is_long_lived(root, name):
        return [f"'{name}' does not exist on the remote; adding a long-lived branch changes the "
                "Git workflow, ask the owner first"]
    return problems


def check_rebase(root: Path, arguments: list[str]) -> list[str]:
    upstream = arguments[0] if arguments else "HEAD"
    branch = arguments[1] if len(arguments) > 1 else "HEAD"
    if upstream.startswith("-") or branch.startswith("-"):
        return ["unexpected arguments"]
    commits = (git(root, "rev-list", f"{upstream}..{branch}") or "").split()
    if any(published(root, c) for c in commits):
        return ["this rebase would rewrite published commits; a person must decide"]
    return []


def check_staged(root: Path) -> tuple[list[str], Report]:
    """Branch and code rules. A map that only misses staged files is brought up to date."""
    branch = current_branch(root)
    first = git(root, "rev-parse", "--verify", "-q", "HEAD") is None
    problems = [] if branch is None or first else check_branch(root, branch)
    report = run(root, Scope(staged=True))
    if not problems and only_the_map_is_stale(report) and update_staged_map(root):
        print(f"map updated in this commit: {GRAPH}")
        report = run(root, Scope(staged=True))
    return [f"branch {branch}: {p}" for p in problems], report


def run_hook(root: Path, name: str, arguments: list[str], stdin: str) -> tuple[list[str],
                                                                               Report | None]:
    """Problems found, and the lint report for pre-commit."""
    if name == "commit-msg":
        if not arguments:
            raise NvcError("commit-msg needs the message file")
        return check_commit_message(root, Path(arguments[0])), None
    if name == "pre-push":
        return check_push(root, stdin.splitlines()), None
    if name == "pre-rebase":
        return check_rebase(root, arguments), None
    return check_staged(root)
