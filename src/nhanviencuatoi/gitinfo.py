"""Read-only git queries. None means git could not answer."""

import os
import subprocess
from pathlib import Path


def git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-c", "core.quotepath=off", *args],  # noqa: S607
                              cwd=root, capture_output=True, timeout=30, check=False,
                              env=os.environ | {"GIT_OPTIONAL_LOCKS": "0"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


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
