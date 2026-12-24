"""Import graph: resolution, cycles, layers and modules nobody uses."""

import contextlib
import json
import posixpath
import re
from collections.abc import Callable, Iterable
from typing import Any

from ..mapping.scanner import blank_comments
from .policy import LANGUAGES, Finding, Policy, language

Facts = dict[str, dict[str, Any]]
Read = Callable[[str], bytes | None]
_SUFFIXES = (*LANGUAGES["typescript"], ".vue", ".svelte", ".d.ts")
_FORBIDDEN = {
    "page": {"repository", "controller"}, "component": {"repository", "controller"},
    "hook": {"repository", "controller"}, "service": {"page", "component", "controller"},
    "repository": {"page", "component", "hook", "controller"},
    "utility": {"page", "component", "controller"}}
_ENTRY = re.compile(r"(^|/)(main|index|app|server|cli|setup|conftest|manage|wsgi|asgi|__init__|"
                    r"__main__|middleware|instrumentation)\.\w+$|\.config\.\w+$|\.d\.ts$|"
                    r"(^|/)(pages|app|routes|scripts|bin|migrations|public|examples?|"
                    r"benchmarks?|fixtures?)/", re.I)


class Resolver:
    """Finds the project file behind an import, or None for packages and unknowns."""

    def __init__(self, files: Iterable[str], read: Read) -> None:
        self.files = set(files)
        self.read = read
        self.configs: dict[str, tuple[str, dict[str, list[str]]] | None] = {}
        self.modules: dict[str, str] = {}
        self.packages: dict[str, str] | None = None
        for path in sorted(f for f in self.files if f.endswith(".py")):
            folder, name = posixpath.split(path)
            package, top = folder, folder
            while top and f"{top}/__init__.py" in self.files:
                top = posixpath.dirname(top)
            stem = "" if name == "__init__.py" else name[:-3]
            for start in {top, ""}:
                inner = posixpath.relpath(package or ".", start or ".")
                dotted = ".".join(p for p in (*inner.split("/"), stem) if p not in ("", "."))
                self.modules.setdefault(dotted, path)

    def script(self, importer: str, target: str) -> str | None:
        target = target.split("?")[0]
        if target.startswith("."):
            return self._file(posixpath.join(posixpath.dirname(importer), target))
        return self._alias(importer, target) or self._package(target)

    def _package(self, target: str) -> str | None:
        """A package of this workspace, by the name in its package.json."""
        if self.packages is None:
            self.packages = {}
            for path in sorted(f for f in self.files if posixpath.basename(f) == "package.json"):
                with contextlib.suppress(ValueError, AttributeError, TypeError):
                    name = json.loads(self.read(path) or b"{}").get("name")
                    self.packages.setdefault(str(name), posixpath.dirname(path))
        parts = target.split("/")
        size = 2 if target.startswith("@") else 1
        folder = self.packages.get("/".join(parts[:size]))
        if folder is None:
            return None
        inner = "/".join(parts[size:]) or "index"
        return (self._file(posixpath.join(folder, "src", inner))
                or self._file(posixpath.join(folder, inner)))

    def _alias(self, importer: str, target: str) -> str | None:
        config = self._config(posixpath.dirname(importer))
        if config is None:
            return None
        base, paths = config
        for pattern, places in paths.items():
            head, star, tail = pattern.partition("*")
            if not (target.startswith(head) and target.endswith(tail)
                    and (star or target == pattern)):
                continue
            middle = target[len(head):len(target) - len(tail)] if star else ""
            for place in places:
                if found := self._file(posixpath.join(base, place.replace("*", middle))):
                    return found
        return self._file(posixpath.join(base, target)) if paths or base else None

    def _file(self, path: str) -> str | None:
        path = posixpath.normpath(path)
        stem = re.sub(r"\.[cm]?jsx?$", "", path)
        options = [path, *(path + s for s in _SUFFIXES), *(stem + s for s in _SUFFIXES),
                   *(f"{path}/index{s}" for s in _SUFFIXES)]
        return next((o for o in options if o in self.files), None)

    def _config(self, folder: str) -> tuple[str, dict[str, list[str]]] | None:
        if folder not in self.configs:
            own = next((p for n in ("tsconfig.json", "jsconfig.json")
                        if (p := posixpath.join(folder, n)) in self.files), None)
            self.configs[folder] = (self._load(own) if own else
                                    self._config(posixpath.dirname(folder)) if folder else None)
        return self.configs[folder]

    def _load(self, path: str, depth: int = 0) -> tuple[str, dict[str, list[str]]] | None:
        text = blank_comments((self.read(path) or b"").decode("utf-8", "replace"))
        try:
            data = json.loads(re.sub(r",(\s*[}\]])", r"\1", text))
            options = data.get("compilerOptions", {})
            inherits = str(data.get("extends", "")).startswith(".") and depth < 5
            if "paths" not in options and inherits:
                parent = posixpath.normpath(posixpath.join(posixpath.dirname(path),
                                                           data["extends"]))
                parent = parent if parent.endswith(".json") else f"{parent}.json"
                return self._load(parent, depth + 1) if parent in self.files else None
            if "paths" not in options and depth < 5:
                for item in data.get("references", []):  # Vite keeps the options there
                    other = posixpath.normpath(posixpath.join(posixpath.dirname(path),
                                                              item["path"]))
                    other = other if other.endswith(".json") else f"{other}/tsconfig.json"
                    found = self._load(other, depth + 1) if other in self.files else None
                    if found and found[1]:
                        return found
            base = posixpath.normpath(posixpath.join(posixpath.dirname(path) or ".",
                                                     options.get("baseUrl", ".")))
            return ("" if base == "." else base), dict(options.get("paths", {}))
        except (ValueError, AttributeError, TypeError, KeyError):
            return None

    def python(self, importer: str, item: dict[str, Any]) -> list[str]:
        module = item["module"]
        if item["level"]:
            folder = importer
            for _ in range(item["level"]):
                folder = posixpath.dirname(folder)
            path = "/".join(p for p in (folder, *module.split(".")) if p)
            names = [f"{path}/{n}" for n in item["names"]]
            inner = [f for n in names for f in (f"{n}.py", f"{n}/__init__.py") if f in self.files]
            own = [f for f in (f"{path}.py", f"{path}/__init__.py") if f in self.files]
        else:
            inner = [self.modules[k] for n in item["names"] if (k := f"{module}.{n}")
                     in self.modules]
            own = [self.modules[module]] if module in self.modules else []
        only_submodules = inner and len(inner) == len(item["names"])
        return inner if only_submodules else inner + own


TYPE, LAZY, LOADED = 0, 1, 2  # erased, loaded on demand, loaded with the importer
Edges = dict[str, dict[str, int]]


def _strength(item: dict[str, Any], target: dict[str, Any]) -> int:
    symbols = item.get("symbols")
    if item["type"] or (symbols and set(symbols) <= set(target.get("types", ()))):
        return TYPE
    return LAZY if item.get("lazy") else LOADED


def import_edges(facts: Facts, resolver: Resolver) -> Edges:
    """{importer: {imported: how it is loaded}}"""
    edges: Edges = {}
    for path, fact in facts.items():
        links = edges.setdefault(path, {})
        for item in fact.get("imports", ()):
            if language(path) == "python":
                found = resolver.python(path, item)
            else:
                target = resolver.script(path, item["module"])
                found = [target] if target else []
            for target in found:
                if target != path:
                    links[target] = max(links.get(target, TYPE),
                                        _strength(item, facts.get(target, {})))
    return edges


def components(graph: dict[str, list[str]]) -> list[list[str]]:
    """Strongly connected groups of two or more (Tarjan, without recursion)."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    active: set[str] = set()
    groups = []
    for start in graph:
        work = [(start, iter(graph[start]))] if start not in index else []
        while work:
            node, targets = work[-1]
            if node not in index:
                index[node] = low[node] = len(index)
                stack.append(node)
                active.add(node)
            following = next((t for t in targets if t in graph and (t not in index or t in active)),
                             None)
            if following is None:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    cut = stack.index(node)
                    group, stack[cut:] = stack[cut:], []
                    active.difference_update(group)
                    groups.append(group)
            elif following in index:
                low[node] = min(low[node], index[following])
            else:
                work.append((following, iter(graph[following])))
    return [sorted(g) for g in groups if len(g) > 1]


def graph_findings(facts: Facts, edges: Edges, policy: Policy) -> list[Finding]:
    runtime = {p: sorted(t for t, how in links.items() if how == LOADED)
               for p, links in edges.items()}
    findings = []
    for group in components(runtime):
        members = set(group)
        links = [f"{p} -> {t}" for p in group for t in runtime[p] if t in members]
        findings.append(Finding(
            "circular-dependency", group[0], len(links), 0, "; ".join(links[:8]),
            symbol=" ".join(group), touches=tuple(group)))
    for path, all_links in edges.items():
        targets = sorted(t for t, how in all_links.items() if how != TYPE)
        kind = policy.kind(path).name
        wrong = [t for t in targets if policy.kind(t).name in _FORBIDDEN.get(kind, ())]
        sql = facts[path].get("sql", []) if kind in ("page", "component", "controller") else []
        for target in wrong:
            findings.append(Finding("layer-violation", path, 1, 0, symbol=target,
                                    evidence=f"{kind} imports {policy.kind(target).name}"))
        if sql:
            findings.append(Finding("layer-violation", path, len(sql), 0, symbol="SQL",
                                    evidence=f"SQL in a {kind}, line {sql[0]}"))
    return findings + _unreferenced(facts, edges, policy)


def _unreferenced(facts: Facts, edges: Edges, policy: Policy) -> list[Finding]:
    used = {t for links in edges.values() for t in links}
    connected = {language(p) for p, links in edges.items() if links}
    return [Finding("unreferenced-module", path, 1, 0, "no file in the project imports it",
                    severity="warning")
            for path, fact in facts.items()
            if path not in used and language(path) in connected and not _ENTRY.search(path)
            and policy.kind(path).name != "test" and not fact.get("entry")]
