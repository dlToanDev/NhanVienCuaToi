"""Freshness of the project map, feature map and memory. A signal, not proof that text is right."""

import json
from typing import Any

from .. import memory, schema
from ..errors import NvcError
from ..hashing import text_digest
from ..mapping.files import source_files
from ..mapping.graph import GRAPH
from ..paths import HOME
from .policy import Finding, Policy
from .tree import Tree

FEATURES = f"{HOME}/maps/features.json"
CONFIG = f"{HOME}/config.json"


def _json(tree: Tree, path: str) -> Any:
    raw = tree.read(path)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError as err:
        raise NvcError(f"cannot read {path}: {err}") from None


def _map(tree: Tree) -> list[Finding]:
    graph = _json(tree, GRAPH)
    if graph is None:
        deleted = tree.read_ref(GRAPH) is not None
        return [Finding("map-stale", GRAPH, 1, 0, "the map was deleted")] if deleted else []
    inputs = graph.get("inputs", {})
    options = (_json(tree, CONFIG) or {}).get("scan", {})
    present = set(tree.files)
    wanted = set(source_files(tree.root, options.get("include", ()), options.get("exclude", ())))
    # Files that are only in the working tree are unfinished work, not part of a staged check.
    gone = {p for p in inputs if tree.read(p) is None and not (tree.root / p).is_file()}
    structure = sorted(gone | ((wanted & present) - set(inputs)))
    edited = sorted(p for p, digest in inputs.items() if p in tree.changed
                    and (raw := tree.read(p)) is not None and text_digest(raw) != digest)
    found = []
    if structure:
        found.append(Finding("map-stale", GRAPH, len(structure), 0, "added or deleted: "
                             + ", ".join(structure[:8]), touches=tuple(structure)))
    if edited:  # locations are checked against the file when they are used
        found.append(Finding("map-outdated", GRAPH, len(edited), 0, "edited since the scan: "
                             + ", ".join(edited[:8]), "warning", touches=tuple(edited)))
    return found


def _covers(reference: str, path: str) -> bool:
    return path == reference or path.startswith(reference.rstrip("/") + "/")


def _features(tree: Tree, policy: Policy) -> list[Finding]:
    data = _json(tree, FEATURES)
    if data is None:
        return []
    schema.validate("features", data)
    found = []
    mapped: list[str] = []
    for feature in data["features"]:
        mapped += feature["paths"]
        references = [*feature["paths"], *feature["docs"], *feature["tests"]]
        for reference in references:
            if not any(_covers(reference, f) for f in tree.files):
                found.append(Finding("feature-map-broken", FEATURES, 1, 0,
                                     f"feature {feature['id']}: file does not exist",
                                     symbol=reference, touches=(FEATURES, reference)))

        def touched(part: str, feature: dict[str, Any] = feature) -> list[str]:
            return [c for c in sorted(tree.changed) if any(_covers(r, c) for r in feature[part])]

        idle = [p for p in ("docs", "tests") if feature[p] and not touched(p)]
        if touched("paths") and idle:
            found.append(Finding("feature-unchecked", FEATURES, len(idle), 0,
                                 f"{', '.join(touched('paths')[:3])} changed, but not its "
                                 + " or ".join(idle), "warning", feature["id"],
                                 tuple(touched("paths"))))
    return found + [Finding("feature-unmapped", path, 1, 0, "page in no feature", "warning")
                    for path in tree.files if policy.kind(path).name == "page"
                    and not any(_covers(m, path) for m in mapped)]


def _memory(tree: Tree) -> list[Finding]:
    return [Finding("memory-stale", memory.FILES[e["kind"]], 1, 0,
                    f"{e['source']} changed since: {e['text'][:120]}", symbol=e["id"],
                    touches=(e["source"],))
            for e in memory.entries(tree.root, tree.read) if e["stale"]]


def document_findings(tree: Tree, policy: Policy) -> list[Finding]:
    return [*_map(tree), *_features(tree, policy), *_memory(tree)]
