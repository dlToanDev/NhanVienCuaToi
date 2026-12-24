"""The files under review: working tree or git index, and what changed since a reference."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from ..errors import NvcError
from ..gitinfo import git
from ..mapping.files import SKIP_DIRS

MAX_BYTES = 5_000_000


@dataclass(frozen=True)
class Scope:
    everything: bool = False
    staged: bool = False
    base: str | None = None
    cache: bool = True

    @property
    def mode(self) -> str:
        return ("all" if self.everything else "staged" if self.staged
                else "base" if self.base else "changed")


@dataclass
class Tree:
    root: Path
    files: list[str]
    changed: set[str]
    ref: str | None = None
    renamed: dict[str, str] = field(default_factory=dict)  # new path: old path
    from_index: set[str] = field(default_factory=set)
    staged: bool = False

    def read(self, path: str) -> bytes | None:
        if path in self.from_index:
            out = git(self.root, "show", f":./{path}")
            return None if out is None else out.encode()
        if self.staged and path not in self._tracked:
            return None
        target = self.root / path
        if target.is_symlink() or not target.is_file() or target.stat().st_size > MAX_BYTES:
            return None
        return target.read_bytes()

    def read_ref(self, path: str) -> bytes | None:
        out = git(self.root, "show", f"{self.ref}:./{path}") if self.ref else None
        return None if out is None else out.encode()

    def __post_init__(self) -> None:
        self._tracked = set(self.files)


def _split(text: str | None) -> list[str]:
    return [p for p in (text or "").split("\0") if p]


def name_status(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """Parse `--name-status -z` into {path: letter} and {new: old}."""
    parts, states, renamed = _split(text), {}, {}
    while len(parts) > 1:
        letter = parts.pop(0)[0]
        path = parts.pop(0)
        if letter in "RC" and parts:
            old, path = path, parts.pop(0)
            if letter == "R":
                renamed[path] = old
                states[old] = "D"
        states[path] = letter
    return states, renamed


def _walk(root: Path) -> list[str]:
    found = []
    for folder, directories, names in os.walk(root, followlinks=False):
        directories[:] = [d for d in directories if d not in SKIP_DIRS]
        found += [Path(folder, n).relative_to(root).as_posix() for n in names]
    return sorted(found)


def merge_base(root: Path, base: str) -> str:
    found = None if base.startswith("-") else git(root, "merge-base", base, "HEAD")
    if not found:
        raise NvcError(f"cannot compare with {base!r}: the commit or the history between is "
                       "missing. In a shallow clone fetch the full history (fetch-depth: 0)")
    return found.strip()


def open_tree(root: Path, scope: Scope) -> Tree:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if listed is None:
        if scope.staged or scope.base:
            raise NvcError("this check needs a git repository")
        files = _walk(root)
        return Tree(root, files, set(files))
    head = git(root, "rev-parse", "--verify", "-q", "HEAD")
    ref = merge_base(root, scope.base) if scope.base else head.strip() if head else None
    untracked = set(_split(git(root, "ls-files", "-z", "--others", "--exclude-standard")))
    options = ["diff", "-M", "--name-status", "-z", "--relative"]
    if scope.staged:
        diff = git(root, *options, "--cached")
        files = sorted(set(_split(listed)) - untracked)
        modified = set(_split(git(root, "diff", "--name-only", "-z", "--relative")))
    else:
        diff = git(root, *options, ref) if ref else ""
        files = sorted(p for p in set(_split(listed)) if (root / p).is_file())
        modified = set()
    if diff is None:
        raise NvcError("git could not list the changes")
    states, renamed = name_status(diff)
    changed = set(states) if scope.staged else set(states) | untracked
    if scope.everything or (ref is None and not scope.staged):
        changed = set(files) | changed
    return Tree(root, files, changed, ref, renamed, modified, scope.staged)
