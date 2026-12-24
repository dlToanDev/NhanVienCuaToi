"""Which source files the project map covers."""

import os
from collections.abc import Sequence
from fnmatch import fnmatch
from pathlib import Path

SKIP_DIRS = {"node_modules", "dist", "build", "coverage", ".git", ".next", ".venv", "venv",
             "__pycache__", ".nhanviencuatoi", "vendor", "target", "test-results"}
CODE = (".tsx", ".jsx", ".ts", ".js", ".mjs")
STYLES = (".css", ".scss")  # no nodes, but a change can move everything on the page
SUFFIXES = (*CODE, *STYLES, ".py", ".sql", ".prisma")
MAX_BYTES = 1_000_000


def source_files(root: Path, include: Sequence[str], exclude: Sequence[str]) -> list[str]:
    found: list[str] = []
    for folder, directories, names in os.walk(root, followlinks=False):
        directories[:] = sorted(d for d in directories if d not in SKIP_DIRS)
        for name in names:
            path = Path(folder, name)
            relative = path.relative_to(root).as_posix()
            wanted = name.endswith(SUFFIXES) or name in ("openapi.json", "swagger.json")
            if (not wanted or path.is_symlink() or "\\" in relative
                    or path.stat().st_size > MAX_BYTES
                    or (include and not any(fnmatch(relative, p) for p in include))
                    or any(fnmatch(relative, p) for p in exclude)):
                continue
            found.append(relative)
    return sorted(found)
