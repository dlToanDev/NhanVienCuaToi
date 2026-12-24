"""Run git. Callers only read, except governance/map_update.py. None means git could not answer."""

import os
import subprocess
from collections.abc import Sequence
from pathlib import Path


def git_bytes(root: Path, *args: str, stdin: bytes | None = None) -> bytes | None:
    try:
        done = subprocess.run(["git", "-c", "core.quotepath=off", *args],  # noqa: S607
                              cwd=root, capture_output=True, timeout=60, check=False,
                              input=stdin,
                              env=os.environ | {"GIT_OPTIONAL_LOCKS": "0"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def git(root: Path, *args: str) -> str | None:
    out = git_bytes(root, *args)
    return None if out is None else out.decode("utf-8", "replace")


def blobs(root: Path, names: Sequence[str]) -> dict[str, bytes]:
    """Content of many objects (`sha` or `rev:./path`) with one git process."""
    names = [n for n in names if "\n" not in n]
    out = git_bytes(root, "cat-file", "--batch", stdin="\n".join([*names, ""]).encode())
    found: dict[str, bytes] = {}
    position = 0
    for name in names if out else ():
        assert out is not None  # noqa: S101  for the type checker
        end = out.index(b"\n", position)
        header = out[position:end].split()
        position = end + 1
        if header[-1] in (b"missing", b"ambiguous") or not header[-1].isdigit():
            continue
        size = int(header[-1])
        found[name] = out[position:position + size]
        position += size + 1
    return found


def published(root: Path, revision_: str) -> bool:
    """Whether any remote-tracking branch already contains this commit."""
    return bool(git(root, "for-each-ref", "--count=1", f"--contains={revision_}", "refs/remotes"))


def revision(root: Path) -> str | None:
    out = git(root, "rev-parse", "HEAD")
    return out.strip() if out else None


def changed_paths(root: Path) -> list[str] | None:
    """Tracked and untracked changes against HEAD, relative to root."""
    out = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", ".")
    prefix = git(root, "rev-parse", "--show-prefix")
    if out is None or prefix is None:
        return None
    parts, paths = out.split("\0"), []
    while parts:
        entry = parts.pop(0)
        if not entry:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC" and parts:
            paths.append(parts.pop(0))
    return sorted({p.removeprefix(prefix.strip()) for p in paths})
