"""Keep every write inside the project."""

import re
from pathlib import Path

from .errors import NvcError

HOME = ".nhanviencuatoi"


def project_root(path: Path) -> Path:
    root = path.resolve()
    if not root.is_dir():
        raise NvcError(f"not a directory: {root}")
    if root in (Path(root.anchor), Path.home().resolve()):
        raise NvcError(f"refusing to use {root} as a project")
    return root


def safe_path(root: Path, relative: str) -> Path:
    """Join without following symlinks or leaving root."""
    parts = relative.split("/")
    if (not relative or "\\" in relative or "\0" in relative
            or re.match(r"^([A-Za-z]:|/)", relative)
            or any(p in ("", ".", "..") for p in parts)):
        raise NvcError(f"unsafe path: {relative!r}")
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise NvcError(f"refusing to follow symlink: {current}")
    return current
