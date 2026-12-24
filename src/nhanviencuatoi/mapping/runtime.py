"""Merge a web-inspector capture into the map."""

from collections import Counter
from typing import Any

from .. import schema
from ..text import fold
from .graph import Graph, pages_of, route_matches
from .scanner import slug


def _find(graph: Graph, element: dict[str, Any], route: str) -> list[dict[str, Any]]:
    elements = [n for n in graph["nodes"] if n["kind"] == "element"]
    on_page = [n for n in elements
               if any(route_matches(r, route) for r in pages_of(graph, n["id"]))]
    locator = element["locator"]
    if element.get("nvc_id"):
        return [n for n in elements if n["id"] == f"element:{element['nvc_id']}"]
    if locator.get("test_id"):
        hits = [n for n in elements
                if n.get("locator", {}).get("test_id") == locator["test_id"]]
        return [n for n in hits if n in on_page] or hits
    name = fold(locator.get("name", ""))
    return [n for n in on_page if name and fold(n.get("label", "")) == name
            and n.get("locator", {}).get("role") == locator.get("role")]


def _note(graph: Graph, reason: str) -> None:
    item = {"path": "runtime", "reason": reason}
    if item not in graph["unresolved"]:
        graph["unresolved"].append(item)


def _runtime_node(graph: Graph, identifier: str, route: str) -> dict[str, Any]:
    for node in graph["nodes"]:
        if node["id"] == identifier:
            return node  # type: ignore[no-any-return]
    node = {"id": identifier, "kind": "element", "route": route, "provenance": "runtime",
            "confidence": "verified", "locator": {}}
    graph["nodes"].append(node)
    return node


def merge_runtime(graph: Graph, document: dict[str, Any]) -> dict[str, int]:
    schema.validate("runtime", document)
    stats = {"matched": 0, "created": 0}
    for capture in document["captures"]:
        route = capture["route"]

        def key(element: dict[str, Any]) -> tuple[str, ...]:
            loc = element["locator"]
            return (element.get("nvc_id", ""), loc.get("test_id", ""), loc.get("role", ""),
                    fold(loc.get("name", "")))

        counts = Counter(key(e) for e in capture["elements"])
        positions: Counter[tuple[str, ...]] = Counter()
        for element in capture["elements"]:
            identity, locator = key(element), element["locator"]
            positions[identity] += 1
            name = locator.get("name") or locator.get("test_id") or ""
            repeated = counts[identity] > 1
            matches = _find(graph, element, route)
            if positions[identity] == 1 and repeated:
                _note(graph, f"'{name[:80]}' appears {counts[identity]} times on {route}")
            if len(matches) == 1:
                node = matches[0]
                stats["matched"] += 1
            else:
                # Everything visible competes for a position, even when we cannot say what it is.
                role = locator.get("role", "any")
                node = _runtime_node(graph, f"element:runtime:{route}#{role}."
                                            f"{slug(name) or 'unnamed'}", route)
                stats["created"] += 1
                if len(matches) > 1:
                    _note(graph, f"'{name[:80]}' on {route} matches several nodes")
                if repeated or len(matches) > 1 or not slug(name):
                    node["confidence"] = "unknown"
            if not node.get("label") and locator.get("name"):
                node["label"] = locator["name"]
            node["locator"] = {**locator, **node.get("locator", {})}
            if node["confidence"] == "inferred":
                node["confidence"] = "verified"
            observation = {"route": route, "viewport": capture["viewport"],
                           "captured_at": document["captured_at"],
                           "revision": document.get("revision")}
            observation |= {k: capture[k] for k in ("state", "theme") if k in capture}
            if repeated:
                observation["index"] = positions[identity]
            observation |= {k: element[k] for k in
                            ("bounds", "visible", "enabled", "obscured", "color") if k in element}
            node["observations"] = [
                o for o in node.get("observations", [])
                if not o.get("stale") and _slot(o) != _slot(observation)] + [observation]
    return stats


def _slot(observation: dict[str, Any]) -> tuple[Any, ...]:
    viewport = observation["viewport"]
    return (observation.get("route"), viewport["width"], viewport["height"],
            observation.get("state"), observation.get("theme"), observation.get("index"))
