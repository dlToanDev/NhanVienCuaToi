"""Bring the staged map in step with the staged files. The only code here that writes to git."""

import json
import os
from pathlib import Path
from typing import Any

from .. import schema
from ..gitinfo import git, git_bytes
from ..mapping.files import source_files
from ..mapping.graph import GRAPH, Graph, save_graph
from ..mapping.scanner import carry_over, scan_files
from ..paths import safe_path
from .documents import CONFIG
from .lint import Report, Scope
from .tree import Tree, open_tree


def only_the_map_is_stale(report: Report) -> bool:
    failing = [f for f in report["findings"]
               if f["severity"] == "error" and f["status"] in ("new", "worse")]
    return bool(failing) and all(f["rule"] == "map-stale" for f in failing)


def _temporary_index() -> bool:
    """`git commit <paths>` commits a throw-away index; the real one would miss our change."""
    return Path(os.environ.get("GIT_INDEX_FILE", "index")).name.startswith("next-index")


def _staged_sources(tree: Tree, old: Graph) -> dict[str, bytes]:
    raw = tree.read(CONFIG)
    options = json.loads(raw).get("scan", {}) if raw else {}
    wanted = set(source_files(tree.root, options.get("include", ()), options.get("exclude", ())))
    # Deleted in the working tree only: still part of what is committed.
    wanted |= {p for p in old["inputs"] if not (tree.root / p).exists()}
    return {p: content for p in wanted & set(tree.files) if (content := tree.read(p)) is not None}


def _observed(graph: Any) -> dict[str, Any]:
    """What a browser saw. Everything else in a map can be scanned again."""
    return {n["id"]: [{k: v for k, v in o.items() if k != "stale"} for o in n["observations"]]
            for n in graph["nodes"] if n.get("observations")}


def _stage(root: Path, content: bytes) -> bool:
    prefix = git(root, "rev-parse", "--show-prefix")
    blob = git_bytes(root, "hash-object", "-w", "--stdin", stdin=content)
    if prefix is None or blob is None:
        return False
    entry = f"100644,{blob.decode().strip()},{prefix.strip()}{GRAPH}"
    return git(root, "update-index", "--cacheinfo", entry) is not None


def update_staged_map(root: Path) -> bool:
    """False when nothing was changed; the check that failed then stands."""
    tree = open_tree(root, Scope(staged=True))
    raw = tree.read(GRAPH)
    if raw is None or _temporary_index():
        return False
    old = json.loads(raw)
    schema.validate("map", old)
    sources = _staged_sources(tree, old)
    new = carry_over(old, scan_files(root, sorted(sources), sources.__getitem__))
    schema.validate("map", new)
    path = safe_path(root, GRAPH)
    mine = json.loads(path.read_bytes()) if path.is_file() else None
    if not _stage(root, (json.dumps(new, indent=1, ensure_ascii=False) + "\n").encode()):
        return False
    if mine is not None and _observed(mine) == _observed(old):
        save_graph(root, new)
    return True
