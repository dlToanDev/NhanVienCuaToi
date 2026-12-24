"""Tolerant static scanner for React/TypeScript, Express, OpenAPI, SQL and Prisma.

It is a lexer with heuristics, not a compiler. What it recognises but cannot resolve is
recorded in `unresolved`; nothing here is ever marked `verified`.
"""

import json
import os
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..gitinfo import revision
from ..hashing import text_digest
from ..text import fold
from .files import CODE, STYLES, source_files
from .graph import GRAPH, Graph, load_raw, mark_stale_positions

MAX_LINE = 5_000  # longer lines mean generated or minified code
TEST_FILE = re.compile(r"(\.(test|spec)\.[a-z]+$)|((^|/)test_[^/]+\.py$)|(_test\.py$)")
HTML_ROLES = {"button": "button", "a": "link", "Link": "link", "NavLink": "link",
              "select": "combobox", "textarea": "textbox", "input": "textbox"}
INPUT_ROLES = {"checkbox": "checkbox", "radio": "radio", "submit": "button", "button": "button",
               "range": "slider", "number": "spinbutton", "search": "searchbox"}
VERBS = "get|post|put|patch|delete"
SERVERS = {"app", "router", "server", "api", "bp", "blueprint"}
ATTRIBUTE = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|"""
                       r"""\{\s*(["'`])((?:(?!\4).)*)\4\s*\}|(\{))""", re.S)
Span = tuple[int, int]


def blank_comments(text: str) -> str:
    """Replace comments with spaces, keeping offsets. Strings are respected."""
    out = list(text)
    i, quote = 0, ""
    while i < len(text):
        char, pair = text[i], text[i:i + 2]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote or (char == "\n" and quote != "`"):
                quote = ""
        elif char in "\"'`":
            quote = char
        elif pair == "/*" or (pair == "//" and (i == 0 or text[i - 1] != ":")):
            end = text.find("*/" if pair == "/*" else "\n", i + 2)
            end = len(text) if end < 0 else end + (2 if pair == "/*" else 0)
            out[i:end] = ["\n" if c == "\n" else " " for c in text[i:end]]
            i = end
            continue
        i += 1
    return "".join(out)


@dataclass
class Tag:
    name: str
    start: int
    end: int
    attrs: dict[str, str | None]  # None: present but dynamic
    closed: bool


def tags(text: str) -> Iterator[Tag]:
    budget = 20 * len(text) + 100_000  # keeps hostile input linear
    for match in re.finditer(r"<([A-Za-z][\w.]*)(?=[\s/>])", text):
        depth, quote, i = 0, "", match.end()
        while i < len(text):
            char = text[i]
            budget -= 1
            if budget < 0:
                return
            if quote:
                quote = "" if char == quote else quote
            elif char in "\"'`":
                quote = char
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            elif char == ">" and depth == 0:
                break
            elif char == "<" and depth == 0:
                i = len(text)  # a comparison, not a tag
            i += 1
        else:
            continue
        raw = text[match.end():i]
        attrs: dict[str, str | None] = {}
        for attr in ATTRIBUTE.finditer(raw):
            value = next((g for g in (attr[2], attr[3], attr[5]) if g is not None), None)
            attrs.setdefault(attr[1], None if value is not None and "${" in value else value)
        yield Tag(match[1], match.start(), i + 1, attrs, raw.rstrip().endswith("/"))


def normal_url(url: str) -> str:
    url = re.sub(r"\$\{[^}]*\}", "{param}", url)
    url = re.split(r"[?#]", url)[0]
    url = re.sub(r"(?<=/):\w+|\{[^}]*\}|<[^>]*>", "{param}", url)
    return url.rstrip("/") or "/"


def slug(text: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", fold(text)))[:60]


@dataclass
class _Module:
    path: str
    text: str
    components: dict[str, Span] = field(default_factory=dict)
    default: str | None = None
    imports: dict[str, tuple[str, str]] = field(default_factory=dict)  # local: (file, exported)

    def component_at(self, offset: int) -> str | None:
        return next((n for n, (a, b) in self.components.items() if a <= offset < b), None)


class _Scan:
    def __init__(self, files: Sequence[str], read: Callable[[str], bytes]) -> None:
        self.read = read
        self.files = set(files)
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.unresolved: list[dict[str, Any]] = []
        self.modules: dict[str, _Module] = {}
        self.inputs: dict[str, str] = {}
        self.elements: list[tuple[str, str, dict[str, Any]]] = []  # key, owner, node

    def node(self, key: str, kind: str, **extra: Any) -> str:
        if key not in self.nodes:
            self.nodes[key] = {"id": key, "kind": kind, "provenance": "static",
                               "confidence": "inferred", **extra}
        return key

    def edge(self, start: str, kind: str, end: str, evidence: str) -> None:
        if start != end:
            self.edges.setdefault((start, kind, end), {
                "from": start, "to": end, "type": kind, "provenance": "static",
                "confidence": "inferred", "evidence": evidence})

    def give_up(self, module: _Module, offset: int, reason: str) -> None:
        self.unresolved.append({"path": module.path, "reason": reason,
                                "line_hint": module.text.count("\n", 0, offset) + 1})

    def source(self, module: _Module, offset: int, symbol: str | None = None) -> dict[str, Any]:
        result: dict[str, Any] = {"path": module.path,
                                  "line_hint": module.text.count("\n", 0, offset) + 1}
        return result | ({"symbol": symbol} if symbol else {})

    def file(self, path: str) -> str:
        return self.node(f"file:{path}", "file", source={"path": path})

    def owner(self, module: _Module, offset: int) -> str:
        name = module.component_at(offset)
        return f"component:{module.path}#{name}" if name else self.file(module.path)

    # -- passes ---------------------------------------------------------------------------

    def run(self) -> None:
        for path in sorted(self.files):
            raw = self.read(path)
            self.inputs[path] = text_digest(raw)
            text = raw.decode("utf-8", "replace")
            if path.endswith(STYLES):
                continue
            if path.endswith(CODE):
                if max(map(len, text.split("\n"))) > MAX_LINE:
                    self.unresolved.append({"path": path, "reason": "minified or generated file"})
                    continue
                text = blank_comments(text)
            self.modules[path] = _Module(path, text)
        code = [m for p, m in self.modules.items() if p.endswith(CODE) and not TEST_FILE.search(p)]
        python = [m for p, m in self.modules.items()
                  if p.endswith(".py") and not TEST_FILE.search(p)]
        for module in self.modules.values():
            self.tables(module)
        for module in code:
            self.declarations(module)
        for module in code:
            self.jsx(module)
            self.client_calls(module)
            self.server_routes(module)
        for module in python:
            self.python_routes(module)
        for module in self.modules.values():
            if module.path.endswith(".json"):
                self.openapi(module)
        self.finish_elements()
        for module in self.modules.values():
            if TEST_FILE.search(module.path):
                self.tests(module)

    def tables(self, module: _Module) -> None:
        patterns = []
        if module.path.endswith(".prisma"):
            patterns = [r"^model\s+(\w+)\s*\{"]
        elif not TEST_FILE.search(module.path):
            patterns = [r"(?i)\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`]?(\w+)"]
        for pattern in patterns:
            for match in re.finditer(pattern, module.text, re.M):
                self.node(f"table:{match[1]}", "table", label=match[1],
                          source=self.source(module, match.start(), match[1]))

    def declarations(self, module: _Module) -> None:
        text = module.text
        starts = [(m.start(), m[1] or m[2]) for m in re.finditer(
            r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\s+([A-Z]\w*)|"
            r"(?:const|let|class)\s+([A-Z]\w*)\b)", text, re.M)]
        others = [m.start() for m in re.finditer(
            r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|const|let|class|type|"
            r"interface)\b", text, re.M)]
        for start, name in starts:
            end = min((o for o in others if o > start), default=len(text))
            if re.search(r"<[A-Za-z>]", text[start:end]) and module.path.endswith(
                    (".tsx", ".jsx", ".js")):
                module.components[name] = (start, end)
                self.node(f"component:{module.path}#{name}", "component", label=name,
                          source=self.source(module, start, name))
        default = re.search(r"^export\s+default\s+(?:async\s+)?(?:function\s+|class\s+)?(\w+)",
                            text, re.M)
        module.default = default[1] if default else None

        for match in re.finditer(r"""^import\s+(?!type\b)([^;'"]{0,2000}?)\s+from\s+"""
                                 r"""["']([^"']+)["']""",
                                 text, re.M):
            target = self.resolve_import(module.path, match[2])
            if target is None:
                if match[2].startswith((".", "@/", "~/")):
                    self.give_up(module, match.start(), f"import not resolved: {match[2]}")
                continue
            self.edge(self.file(module.path), "depends_on", self.file(target), "import")
            clause = match[1]
            for name in re.finditer(r"(\w+)(?:\s+as\s+(\w+))?\s*(?=[,}])", clause):
                module.imports[name[2] or name[1]] = (target, name[1])
            lead = re.match(r"\s*([A-Za-z_$]\w*)\s*(?:,|$)", clause)
            if lead:
                module.imports[lead[1]] = (target, "default")

    def resolve_import(self, importer: str, spec: str) -> str | None:
        if not spec.startswith("."):
            return None
        base = os.path.normpath(os.path.join(os.path.dirname(importer), spec)).replace("\\", "/")
        stem = re.sub(r"\.[mc]?jsx?$", "", base)
        options = [base, *(stem + s for s in CODE), *(f"{base}/index{s}" for s in CODE)]
        return next((o for o in options if o in self.files), None)

    def component(self, module: _Module, name: str) -> str | None:
        if name in module.components:
            return f"component:{module.path}#{name}"
        target, exported = module.imports.get(name, ("", ""))
        other = self.modules.get(target)
        if other is None:
            return None
        wanted = other.default if exported == "default" else exported
        return f"component:{target}#{wanted}" if wanted in other.components else None

    def jsx(self, module: _Module) -> None:
        if not module.path.endswith((".tsx", ".jsx", ".js")):
            return
        found = list(tags(module.text))
        routes = [t for t in found if t.name == "Route"]
        inside_route = [(t.start, t.end) for t in routes if not t.closed or "element" in t.attrs]
        pages: list[tuple[str, Tag]] = []
        for tag in routes:
            self.route(module, tag, module.text[tag.start:tag.end], pages)
        for match in re.finditer(r"""\bpath:\s*(["'])([^"']*)\1\s*,\s*(?:element:\s*<|"""
                                 r"""[Cc]omponent:\s*)([A-Z]\w*)""", module.text):
            page = self.page(match[2], module, match.start())
            self.link_page(module, page, match[3], match.start())
        self.next_page(module)
        for page, tag in pages:
            shell = module.component_at(tag.start)
            if shell:
                self.edge(page, "renders", f"component:{module.path}#{shell}", "router shell")

        for tag in found:
            if any(a < tag.start < b for a, b in inside_route) or tag.name == "Route":
                continue
            owner = module.component_at(tag.start)
            if owner is None:
                continue
            owner_id = f"component:{module.path}#{owner}"
            if tag.name[0].isupper() and tag.name not in HTML_ROLES:
                target = self.component(module, tag.name)
                if target:
                    self.edge(owner_id, "renders", target, f"<{tag.name}>")
            if tag.name in HTML_ROLES or {"data-testid", "data-nvc-id"} & set(tag.attrs):
                self.element(module, tag, owner)
        for name, (start, end) in module.components.items():
            body = module.text[start:end]
            for local, (target, _) in module.imports.items():
                used = re.search(rf"\b{re.escape(local)}\b", body)
                if used and not self.component(module, local):
                    self.edge(f"component:{module.path}#{name}", "depends_on", self.file(target),
                              f"uses {local}")

    def page(self, path: str, module: _Module, offset: int) -> str:
        url = normal_url("/" + path.lstrip("/"))
        return self.node(f"page:{url}", "page", route=url, label=url,
                         source=self.source(module, offset))

    def route(self, module: _Module, tag: Tag, raw: str, pages: list[tuple[str, Tag]]) -> None:
        path = tag.attrs.get("path")
        if path is None:
            if "index" not in raw:
                self.give_up(module, tag.start, "route without a literal path")
                return
            path = "/"
        page = self.page(path, module, tag.start)
        pages.append((page, tag))
        target = re.search(r"(?:element|component|Component)\s*=\s*\{\s*<?\s*([A-Z]\w*)", raw)
        if target:
            self.link_page(module, page, target[1], tag.start)

    def link_page(self, module: _Module, page: str, name: str, offset: int) -> None:
        target = self.component(module, name)
        if target:
            self.edge(page, "renders", target, "route element")
        else:
            self.give_up(module, offset, f"route component not resolved: {name}")

    def next_page(self, module: _Module) -> None:
        match = re.search(r"(?:^|/)app/(.*?/)?page\.(?:tsx|jsx)$", module.path)
        if match and module.default in module.components:
            parts = [re.sub(r"^\[+(?:\.\.\.)?(\w+)\]+$", r"{\1}", p)
                     for p in (match[1] or "").split("/") if p and not p.startswith("(")]
            page = self.page("/".join(parts), module, 0)
            self.edge(page, "renders", f"component:{module.path}#{module.default}", "app router")

    def element(self, module: _Module, tag: Tag, owner: str) -> None:
        test_id, fixed = tag.attrs.get("data-testid"), tag.attrs.get("data-nvc-id")
        role = tag.attrs.get("role") or HTML_ROLES.get(tag.name)
        if tag.name == "input":
            role = INPUT_ROLES.get(tag.attrs.get("type") or "", "textbox")
        label = tag.attrs.get("aria-label")
        if label is None and "aria-label" not in tag.attrs and not tag.closed:
            close = module.text.find(f"</{tag.name}>", tag.end, tag.end + 5_000)
            inner = module.text[tag.end:close] if close >= 0 else "{"
            inner = re.sub(r"<[^>{}]*>", " ", inner)
            label = None if re.search(r"[{}<]", inner) else " ".join(inner.split())
        label = label or tag.attrs.get("placeholder") or tag.attrs.get("title") or None
        key = fixed or test_id or (f"{owner}.{slug(label)}" if label and slug(label) else None)
        if not key:
            self.give_up(module, tag.start, f"<{tag.name}> has no stable key (add data-testid)")
            return
        locator = {k: v for k, v in (("role", role), ("name", label), ("test_id", test_id)) if v}
        node: dict[str, Any] = {"kind": "element", "locator": locator,
                                "source": self.source(module, tag.start, owner)}
        if label:
            node["label"] = label
        self.elements.append((key, f"component:{module.path}#{owner}", node))

    def finish_elements(self) -> None:
        owners: dict[str, set[str]] = {}
        for key, owner, _ in self.elements:
            owners.setdefault(key, set()).add(owner)
        for key, owner, node in self.elements:
            name = f"element:{key}"
            if len(owners[key]) > 1:
                name += "@" + owner.rpartition("#")[2]
                clash = self.nodes.get(name)
                if clash and clash["source"]["path"] != node["source"]["path"]:
                    name += ":" + node["source"]["path"]
            if name in self.nodes:
                self.nodes[name]["confidence"] = "unknown"
                self.unresolved.append({"path": node["source"]["path"],
                                        "line_hint": node["source"]["line_hint"],
                                        "reason": f"several elements share the same key: {name}"})
                continue
            self.node(name, **node)
            self.edge(owner, "contains", name, "JSX")

    def client_calls(self, module: _Module) -> None:
        text = module.text
        for match in re.finditer(r"\bfetch\(\s*", text):
            literal = re.match(r"""(["'`])((?:(?!\1).)+)\1""", text[match.end():], re.S)
            if not literal or not literal[2].startswith(("/", "http")):
                self.give_up(module, match.start(), "fetch with a dynamic URL")
                continue
            rest = text[match.end() + literal.end():][:400].split("fetch(")[0]
            method = re.match(r"""\s*,\s*\{[^;]*?method:\s*["'](\w+)["']""", rest, re.S)
            self.call(module, match.start(), method[1] if method else "GET", literal[2])
        for match in re.finditer(rf"""\b(\w+)\.({VERBS})\(\s*(["'`])((?:/|https?:)[^"'`]*)\3""",
                                 text):
            if match[1] not in SERVERS:
                self.call(module, match.start(), match[2], match[4])

    def call(self, module: _Module, offset: int, method: str, url: str) -> None:
        path = normal_url(re.sub(r"^https?://[^/]+", "", url) or "/")
        name = f"{method.upper()} {path}"
        self.edge(self.owner(module, offset), "calls",
                  self.node(f"endpoint:{name}", "endpoint", label=name), "literal URL")

    def endpoint(self, module: _Module, offset: int, method: str, url: str) -> str:
        name = f"{method.upper()} {normal_url(url)}"
        key = self.node(f"endpoint:{name}", "endpoint", label=name)
        self.nodes[key].setdefault("source", self.source(module, offset))
        self.edge(self.file(module.path), "handles", key, "route declaration")
        return key

    def server_routes(self, module: _Module) -> None:
        pattern = rf"""\b(\w+)\.({VERBS})\(\s*(["'`])(/[^"'`]*)\3\s*,"""
        found = [m for m in re.finditer(pattern, module.text) if m[1] in SERVERS]
        if found and re.search(r"""\.use\(\s*["']/[^"']+["']\s*,""", module.text):
            self.give_up(module, 0, "router mount prefix is not applied to endpoint paths")
        spans = [m.start() for m in found] + [len(module.text)]
        for match, end in zip(found, spans[1:], strict=True):
            key = self.endpoint(module, match.start(), match[2], match[4])
            body = module.text[match.start():end]
            self.sql(key, body)
            for local, (target, _) in module.imports.items():
                if re.search(rf"\b{re.escape(local)}\b", body):
                    self.edge(key, "depends_on", self.file(target), f"handler uses {local}")
        if not found:
            self.sql(self.file(module.path), module.text)

    def python_routes(self, module: _Module) -> None:
        pattern = (rf"""^@(\w+)\.({VERBS}|route)\(\s*(["'])(/[^"']*)\3([^\n]*)""")
        found = list(re.finditer(pattern, module.text, re.M))
        spans = [m.start() for m in found] + [len(module.text)]
        for match, end in zip(found, spans[1:], strict=True):
            methods = [match[2]]
            if match[2] == "route":
                methods = re.findall(r"""["']([A-Z]+)["']""", match[5]) or ["GET"]
            for method in methods:
                self.sql(self.endpoint(module, match.start(), method, match[4]),
                         module.text[match.start():end])

    def sql(self, owner: str, text: str) -> None:
        for kind, pattern in (("reads", r"(?i)(?<!DELETE )\b(?:FROM|JOIN)\s+[\"`]?(\w+)"),
                              ("writes", r"(?i)\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+"
                                         r"[\"`]?(\w+)")):
            for match in re.finditer(pattern, text):
                if f"table:{match[1]}" in self.nodes:
                    self.edge(owner, kind, f"table:{match[1]}", "SQL text")

    def openapi(self, module: _Module) -> None:
        try:
            paths = json.loads(module.text)["paths"]
            items = [(p, m) for p, methods in paths.items() for m in methods
                     if m in VERBS.split("|")]
        except (ValueError, KeyError, TypeError, AttributeError):
            self.give_up(module, 0, "not a readable OpenAPI document")
            return
        for path, method in items:
            self.endpoint(module, 0, method, path)

    def tests(self, module: _Module) -> None:
        key = self.node(f"test:{module.path}", "test", source={"path": module.path})
        literals = {m[2] for m in re.finditer(r"""(["'`])((?:(?!\1)[^\n])+)\1""", module.text)}
        urls = {normal_url(v) for v in literals if v.startswith("/")}
        by_label: dict[str, list[str]] = {}
        for node in list(self.nodes.values()):
            if node["kind"] == "element":
                if node["locator"].get("test_id") in literals:
                    self.edge(key, "verifies", node["id"], "test id in test")
                elif node.get("label") in literals:
                    by_label.setdefault(node["label"], []).append(node["id"])
            elif node["kind"] == "endpoint" and node["label"].split(" ", 1)[1] in urls:
                self.edge(key, "verifies", node["id"], "URL in test (method not checked)")
        for matches in by_label.values():
            if len(matches) == 1:
                self.edge(key, "verifies", matches[0], "label in test")
        for match in re.finditer(r"""\bfrom\s+["'](\.[^"']+)["']""", module.text):
            target = self.resolve_import(module.path, match[1])
            if target:
                self.edge(key, "verifies", self.file(target), "import")


def scan(root: Path, include: Sequence[str] = (), exclude: Sequence[str] = ()) -> Graph:
    return scan_files(root, source_files(root, include, exclude),
                      lambda path: (root / path).read_bytes())


def scan_files(root: Path, files: Sequence[str], read: Callable[[str], bytes]) -> Graph:
    """Scan content from anywhere, for example what is staged."""
    worker = _Scan(files, read)
    worker.run()
    edges = [e for e in worker.edges.values() if e["from"] in worker.nodes and
             e["to"] in worker.nodes]
    return {"schema_version": 1, "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "revision": revision(root), "inputs": worker.inputs,
            "nodes": sorted(worker.nodes.values(), key=lambda n: str(n["id"])),
            "edges": sorted(edges, key=lambda e: (e["from"], e["type"], e["to"])),
            "unresolved": worker.unresolved}


def rescan(root: Path, include: Sequence[str] = (), exclude: Sequence[str] = ()) -> Graph:
    """Scan again, carrying runtime observations over. Changed source makes them stale."""
    new = scan(root, include, exclude)
    return carry_over(load_raw(root), new) if (root / GRAPH).exists() else new


def carry_over(old: Graph, new: Graph) -> Graph:
    nodes = {n["id"]: n for n in new["nodes"]}
    for before in old["nodes"]:
        observations = before.get("observations")
        if not observations:
            continue
        after = nodes.get(before["id"])
        if after is None:
            if before["provenance"] == "runtime" and "source" not in before:
                new["nodes"].append(before)
            continue
        path = after["source"]["path"]
        after["observations"] = observations
        if old["inputs"].get(path) == new["inputs"].get(path):
            after["confidence"] = before["confidence"]
            after.setdefault("label", before.get("label", ""))
            after["locator"] = {**before.get("locator", {}), **after["locator"]}
    changed = {p for p in old["inputs"].keys() | new["inputs"].keys()
               if old["inputs"].get(p) != new["inputs"].get(p)}
    mark_stale_positions(new, changed)
    return new
