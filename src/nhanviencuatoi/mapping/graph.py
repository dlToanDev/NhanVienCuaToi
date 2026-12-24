"""Load, save, check and trace the project map."""

import json
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .. import schema
from ..errors import NvcError
from ..hashing import text_digest
from ..installer import write_atomic
from ..paths import HOME, safe_path
from .files import source_files

Graph = dict[str, Any]
GRAPH = f"{HOME}/maps/graph.json"
OVERRIDES = f"{HOME}/maps/overrides.json"


def load_raw(root: Path) -> Graph:
    path = safe_path(root, GRAPH)
    if not path.exists():
        raise NvcError("no project map yet; run `nvc map scan`")
    return schema.load("map", path)


def save_graph(root: Path, graph: Graph) -> None:
    schema.validate("map", graph)
    path = safe_path(root, GRAPH)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, (json.dumps(graph, indent=1, ensure_ascii=False) + "\n").encode())


def _digest(root: Path, relative: str) -> str | None:
    path = safe_path(root, relative)
    return text_digest(path.read_bytes()) if path.is_file() else None


def load_graph(root: Path) -> Graph:
    """The effective map: overrides applied, nodes with changed source marked stale."""
    graph = load_raw(root)
    digests = {p: _digest(root, p) for p in graph["inputs"]}
    changed = {p for p, digest in digests.items() if digest != graph["inputs"][p]}
    mark_stale_positions(graph, changed)
    for node in graph["nodes"]:
        seen = node.get("observations", [])
        if (node.get("source", {}).get("path") in changed
                or ("source" not in node and seen and all(o.get("stale") for o in seen))):
            node["stale"] = True
    overrides = safe_path(root, OVERRIDES)
    if overrides.exists():
        _apply_overrides(graph, schema.load("overrides", overrides))
    return graph


def _page_files(graph: Graph, route: str) -> set[str] | None:
    """Files that can influence the layout of a route. None: the page is not in the map."""
    nodes = {n["id"]: n for n in graph["nodes"]}
    queue = [n["id"] for n in graph["nodes"]
             if n["kind"] == "page" and route_matches(n["route"], route)]
    if not queue:
        return None
    links: dict[str, list[str]] = {}
    for edge in graph["edges"]:
        if edge["type"] in ("renders", "contains", "depends_on"):
            links.setdefault(edge["from"], []).append(edge["to"])
    seen: set[str] = set()
    while queue:
        current = queue.pop()
        if current not in seen:
            seen.add(current)
            queue += links.get(current, [])
    return {nodes[i]["source"]["path"] for i in seen if "source" in nodes.get(i, {})}


def mark_stale_positions(graph: Graph, changed: set[str]) -> None:
    """A position is only as fresh as every file that lays out its page."""
    if not changed:
        return
    styles = any(p.endswith((".css", ".scss")) for p in changed)
    affected: dict[str, bool] = {}
    for node in graph["nodes"]:
        for seen in node.get("observations", []):
            route = seen.get("route", "")
            if route not in affected:
                files = _page_files(graph, route)
                affected[route] = styles or files is None or bool(files & changed)
            if affected[route]:
                seen["stale"] = True


def _apply_overrides(graph: Graph, overrides: dict[str, Any]) -> None:
    nodes = {n["id"]: n for n in graph["nodes"]}
    for change in overrides["nodes"]:
        node = nodes.get(change["id"])
        if node is None:
            if "kind" not in change:
                raise NvcError(f"override for unknown node {change['id']} needs a kind")
            node = {"provenance": "manual", "confidence": "verified"}
            nodes[change["id"]] = node
            graph["nodes"].append(node)
        node.update(change)
    for edge in overrides["edges"]:
        graph["edges"].append({**edge, "provenance": "manual", "confidence": "verified",
                               "evidence": "override"})


def check_map(root: Path, graph: Graph, include: Sequence[str] = (),
              exclude: Sequence[str] = ()) -> dict[str, Any]:
    digests = {p: _digest(root, p) for p in graph["inputs"]}
    missing = sorted(p for p, d in digests.items() if d is None)
    changed = sorted(p for p, d in digests.items()
                     if d is not None and d != graph["inputs"][p])
    counts = Counter(n["id"] for n in graph["nodes"])
    bad = set(missing) | set(changed)
    symbols = []
    for node in graph["nodes"]:
        source = node.get("source", {})
        path = safe_path(root, source["path"]) if source.get("symbol") else None
        if path and path.is_file() and not re.search(
                rf"\b{re.escape(source['symbol'])}\b", path.read_text("utf-8", "replace")):
            symbols.append(node["id"])
    report: dict[str, Any] = {
        "missing_files": missing, "changed_files": changed,
        "new_files": sorted(set(source_files(root, include, exclude)) - set(graph["inputs"])),
        "duplicate_ids": sorted(k for k, n in counts.items() if n > 1),
        "dangling_edges": [e for e in graph["edges"]
                           if e["from"] not in counts or e["to"] not in counts],
        "missing_symbols": symbols,
        "stale_positions": sorted(n["id"] for n in graph["nodes"]
                                  if any(o.get("stale") for o in n.get("observations", []))),
        "stale_nodes": sorted(n["id"] for n in graph["nodes"]
                              if n.get("source", {}).get("path") in bad),
    }
    report["ok"] = not any(report.values())
    report["unresolved"] = len(graph["unresolved"])
    return report


# After walking up to a container we may follow what it uses, but not its other children.
_FORWARD = {"down": {"contains", "renders", "calls", "handles", "reads", "writes", "depends_on"},
            "owner": {"calls", "depends_on", "handles"}, "page": set()}


def trace(graph: Graph, start: str, depth: int = 6, limit: int = 40) -> dict[str, Any]:
    nodes = {n["id"]: n for n in graph["nodes"]}
    if start not in nodes:
        raise NvcError(f"unknown node: {start}")
    outgoing: dict[str, list[dict[str, Any]]] = {}
    incoming: dict[str, list[dict[str, Any]]] = {}
    for edge in graph["edges"]:
        outgoing.setdefault(edge["from"], []).append(edge)
        incoming.setdefault(edge["to"], []).append(edge)

    seen = {start}
    used: list[dict[str, Any]] = []
    queue = [(start, "start", 0)]
    truncated = False
    while queue:
        current, how, distance = queue.pop(0)
        if distance == depth:
            continue
        steps: list[tuple[dict[str, Any], str, str]] = []
        mode = {"start": "down", "down": "down", "owner": "owner", "page": "page", "test": "page"}
        for edge in outgoing.get(current, []):
            if edge["type"] in _FORWARD[mode[how]]:
                steps.append((edge, edge["to"], "down"))
        for edge in incoming.get(current, []):
            kind = edge["type"]
            if kind == "verifies":
                steps.append((edge, edge["from"], "test"))
            elif kind == "contains" and how == "start":
                steps.append((edge, edge["from"], "owner"))
            elif kind == "renders" and how in ("start", "owner", "page"):
                steps.append((edge, edge["from"], "page"))
            elif kind in ("calls", "depends_on") and how in ("start", "page"):
                steps.append((edge, edge["from"], "page"))
            elif kind in ("reads", "writes") and how == "start":
                steps.append((edge, edge["from"], "page"))
        for edge, target, next_how in steps:
            if target not in nodes:
                continue
            if target not in seen:
                if len(seen) >= limit:
                    truncated = True
                    continue
                seen.add(target)
                queue.append((target, next_how, distance + 1))
            if edge not in used:
                used.append(edge)
    return {"start": start, "nodes": [nodes[i] for i in nodes if i in seen], "edges": used,
            "truncated": truncated}


def pages_of(graph: Graph, node_id: str) -> set[str]:
    """Routes on which a node can appear, from the graph and from captures."""
    nodes = {n["id"]: n for n in graph["nodes"]}
    parents: dict[str, list[str]] = {}
    for edge in graph["edges"]:
        if edge["type"] in ("contains", "renders"):
            parents.setdefault(edge["to"], []).append(edge["from"])
    routes: set[str] = set()
    seen, queue = {node_id}, [node_id]
    while queue:
        current = nodes.get(queue.pop(), {})
        if current.get("route"):
            routes.add(current["route"])
        routes |= {o["route"] for o in current.get("observations", []) if o.get("route")}
        for parent in parents.get(current.get("id", ""), []):
            if parent not in seen:
                seen.add(parent)
                queue.append(parent)
    return routes


def route_matches(pattern: str, path: str) -> bool:
    regex = re.escape(pattern).replace(re.escape("{param}"), "[^/]+")
    return re.fullmatch(regex, path.rstrip("/") or "/") is not None
