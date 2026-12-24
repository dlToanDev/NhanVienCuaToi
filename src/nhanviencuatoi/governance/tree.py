"""The files under review: working tree or git index, and what changed since a reference."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from ..errors import NvcError
from ..gitinfo import blobs, git, git_bytes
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
    index: dict[str, bytes] = field(default_factory=dict)  # staged content that may differ
    staged: bool = False
    in_git: bool = False
    incoming: str | None = None  # the other side of a merge in progress

    def read(self, path: str) -> bytes | None:
        if path in self.index:
            return self.index[path]
        if self.staged and path not in self._tracked:
            return None
        target = self.root / path
        if target.is_symlink() or not target.is_file() or target.stat().st_size > MAX_BYTES:
            return None
        return target.read_bytes()

    def read_ref(self, path: str) -> bytes | None:
        return self._show(self.ref, path) if self.ref else None

    def _show(self, revision: str, path: str) -> bytes | None:
        return git_bytes(self.root, "show", f"{revision}:./{path}")

    def read_incoming(self, path: str) -> bytes | None:
        return self._show(self.incoming, path) if self.incoming else None

    def read_last(self, path: str) -> bytes | None:
        """The reference version, or the last one in history when it was deleted before."""
        found = self.read_ref(path)
        if found is None and self.ref and (sha := self.last_change(path)):
            found = self._show(f"{sha}^", path)
        return found

    def last_change(self, path: str) -> str | None:
        out = git(self.root, "log", "-1", "--format=%H", self.ref, "--", path) if self.ref else None
        return out.strip() or None if out else None

    def renames_since(self, revision: str) -> dict[str, str]:
        options = ["--cached"] if self.staged else []
        out = git(self.root, "diff", "-M", "--name-status", "-z", "--relative", *options, revision)
        return name_status(out or "")[1] | self.renamed

    def unmeasured(self) -> list[str]:
        """Files that exist but whose content or name cannot be read."""
        large = [p for p in self.files if p not in self.index and (f := self.root / p).is_file()
                 and not f.is_symlink() and f.stat().st_size > MAX_BYTES]
        return large + self.unreadable

    def __post_init__(self) -> None:
        self._tracked = set(self.files)
        self.unreadable = [p for p in self.files if "\ufffd" in p]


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


def _index_content(root: Path) -> dict[str, bytes]:
    """Content of staged files whose working copy differs, or that git was told not to look at."""
    names = set(_split(git(root, "diff", "--name-only", "-z", "--relative")))
    names |= {e[2:] for e in _split(git(root, "ls-files", "-v", "-z"))
              if e[0].islower() or e[0] == "S"}
    shas = {}
    for entry in _split(git(root, "ls-files", "-s", "-z")):
        meta, _, path = entry.partition("\t")
        mode, sha, stage = meta.split()
        if path in names and stage == "0" and mode.startswith("100"):
            shas[path] = sha
    content = blobs(root, sorted(set(shas.values())))
    return {p: content[s] for p, s in shas.items() if s in content}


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
        index = _index_content(root)
    else:
        diff = git(root, *options, ref) if ref else ""
        files = sorted(p for p in set(_split(listed)) if "\ufffd" in p or (root / p).is_file())
        index = {}
    if diff is None:
        raise NvcError("git could not list the changes")
    states, renamed = name_status(diff)
    changed = set(states) if scope.staged else set(states) | untracked
    if scope.everything or (ref is None and not scope.staged):
        changed = set(files) | changed
    merging = None if scope.base else git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD")
    return Tree(root, files, changed, ref, renamed, index, scope.staged, True,
                merging.strip() if merging else None)
