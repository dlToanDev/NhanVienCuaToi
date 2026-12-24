"""Every built-in measurement for one tree. Judging against policy and debt happens in lint."""

import contextlib
import json
import re
from collections import defaultdict
from typing import Any

from .. import __version__
from ..feedback.redaction import find_secrets
from ..gates.approval import state_file
from ..hashing import sha256
from ..installer import write_atomic
from ..paths import HOME
from .imports import Facts, Resolver, graph_findings, import_edges
from .policy import METRICS, Finding, Policy, language
from .python_facts import python_facts
from .script_facts import script_facts
from .tree import Tree

_VERSION = f"{__version__}/2"
_MEMBER = re.compile(r"\s*(?:readonly\s+)?[\w$-]+\??\s*:[^=()]*")  # a type member or CSS
_STRINGS = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'|`[^`\n]*`")
NO_STATEMENTS = {"css", "html", "sql", "shell"}
_FOR = re.compile(r"\bfor\s*\((?:[^()]|\([^()]*\))*\)")
NO_DUPLICATION = {"css", "html"}
_WINDOW = 10
_NEAR = 0.8
SURE = frozenset({"private_key", "token"})


def count_lines(text: str) -> int:
    return text.count("\n") + (not text.endswith("\n") and bool(text))


def _statements(line: str) -> int:
    parts = [re.split(r"[{}]", p)[-1] for p in _STRINGS.sub("''", line).split(";")]
    return sum(1 for p in parts if p.strip() and not _MEMBER.fullmatch(p))


def _dense(lines: list[str]) -> list[int]:
    """Lines that pack several statements together to look short."""
    return [n for n, line in enumerate(lines, 1)
            if line.count(";") > 2 and _statements(_FOR.sub("for", line)) > 3]


def file_facts(path: str, text: str) -> dict[str, Any]:
    kind = language(path)
    facts: dict[str, Any] = {"lines": count_lines(text)}
    if kind not in NO_STATEMENTS:
        facts["dense"] = _dense(text.split("\n"))
    if kind == "python":
        facts |= python_facts(path, text)
    elif kind in ("typescript", "vue", "svelte"):
        facts |= script_facts(path, text)
        if kind != "typescript":
            facts["unused"] = []  # the template may use them
    return facts


def _text(raw: bytes) -> str:
    text = raw.decode("utf-8", "replace").removeprefix("\ufeff")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _load_cache(tree: Tree) -> dict[str, Any]:
    with contextlib.suppress(OSError, ValueError, AttributeError):
        data = json.loads(state_file(tree.root, "cache").read_text("utf-8"))
        if data.get("version") == _VERSION and isinstance(data["files"], dict):
            return dict(data["files"])
    return {}


def collect(tree: Tree, policy: Policy, use_cache: bool) -> tuple[Facts, dict[str, str]]:
    """Facts and text of every handwritten source file. Unchanged files come from the cache."""
    known = _load_cache(tree) if use_cache else {}
    facts: Facts = {}
    texts: dict[str, str] = {}
    fresh: dict[str, Any] = {}
    for path in tree.files:
        if language(path) is None or path.startswith(f"{HOME}/") or policy.excluded_by(path):
            continue
        raw = tree.read(path)
        if raw is None:
            continue
        digest = sha256(raw)
        texts[path] = _text(raw)
        entry = known.get(path)
        if not isinstance(entry, dict) or entry.get("sha256") != digest or "facts" not in entry:
            entry = {"sha256": digest, "facts": file_facts(path, texts[path])}
        fresh[path] = entry
        facts[path] = entry["facts"]
    if use_cache and fresh != known and (tree.root / HOME).is_dir():
        target = state_file(tree.root, "cache")  # outside the project: it vouches for files
        with contextlib.suppress(OSError):  # a cache is optional
            target.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(target, json.dumps({"version": _VERSION, "files": fresh}).encode())
    return facts, texts


def _file_findings(path: str, fact: dict[str, Any], policy: Policy) -> list[Finding]:
    kind, lines = policy.kind(path), fact["lines"]
    found = []
    if lines > kind.limit:
        found.append(Finding("file-size", path, lines, kind.limit, f"{kind.name}, {lines} lines"))
    elif lines > kind.limit * _NEAR:
        found.append(Finding("file-size-near", path, lines, kind.limit,
                             f"{kind.name}, {lines} of {kind.limit} lines", "warning"))
    if "parse_error" in fact:
        found.append(Finding("parse-error", path, 1, 0, fact["parse_error"]))
    if "not_measured" in fact:
        found.append(Finding("not-measured", path, 1, 0, fact["not_measured"]))
    for rule, key in (("dense-lines", "dense"), ("blanket-suppression", "suppressions")):
        if spots := fact.get(key):
            found.append(Finding(rule, path, len(spots), 0,
                                 "line " + ", ".join(map(str, spots[:8]))))
    for name, line in fact.get("unused", ()):
        found.append(Finding("unused-import", path, 1, 0, f"line {line}", symbol=name))
    for name, line in fact.get("unreachable", ()):
        found.append(Finding("dead-code", path, 1, 0, f"unreachable, line {line}", symbol=name))
    return found


def _function_findings(path: str, fact: dict[str, Any], policy: Policy) -> list[Finding]:
    return [Finding(rule, path, function[rule], policy.metrics[rule],
                    f"line {function['line']}", symbol=function["name"],
                    severity=policy.severity(rule, "error" if rule == "function-size"
                                             else "warning"))
            for function in fact.get("functions", ()) for rule in METRICS
            if rule in function and function[rule] > policy.metrics[rule]]


def _unused_private(facts: Facts) -> list[Finding]:
    borrowed = {n for f in facts.values() for i in f.get("imports", ()) for n in i.get("names", ())}
    return [Finding("dead-code", path, 1, 0, f"never used, line {line}", "warning", name)
            for path, fact in facts.items() for name, line in fact.get("private", ())
            if name not in borrowed]


def _normal_lines(text: str) -> list[tuple[int, str]]:
    return [(n, s) for n, line in enumerate(text.split("\n"), 1)
            if len(s := line.strip()) > 3
            and not s.startswith(("import ", "from ", "//", "#", "*"))]


def duplication(texts: dict[str, str], targets: set[str], policy: Policy) -> list[Finding]:
    """Blocks of ten equal lines, here and elsewhere. Reported for the changed files only."""
    places: dict[int, list[tuple[str, int]]] = defaultdict(list)
    normal = {p: _normal_lines(t) for p, t in texts.items()
              if policy.kind(p).name != "test" and language(p) not in NO_DUPLICATION}
    windows: dict[str, list[int]] = {}
    for path, lines in normal.items():
        windows[path] = [hash(tuple(s for _, s in lines[i:i + _WINDOW]))
                         for i in range(len(lines) - _WINDOW + 1)]
        for index, key in enumerate(windows[path]):
            places[key].append((path, index))
    findings = []
    for path in sorted(targets & set(windows)):
        copied: set[int] = set()
        others: set[str] = set()
        for index, key in enumerate(windows[path]):
            twins = [(p, i) for p, i in places[key][:50] if p != path or abs(i - index) >= _WINDOW]
            if twins:
                copied.update(range(index, index + _WINDOW))
                others.update(f"{p}:{normal[p][i][0]}" for p, i in twins[:1])
        share = round(100 * len(copied) / len(normal[path]), 1) if copied else 0
        if share > policy.metrics["duplication"]:
            findings.append(Finding(
                "duplication", path, share, policy.metrics["duplication"],
                f"{len(copied)} lines repeat {', '.join(sorted(others)[:3])}",
                policy.severity("duplication", "warning")))
    return findings


def unmeasured(tree: Tree, policy: Policy) -> list[Finding]:
    return [Finding("not-measured", path, 1, 0, "the file is over 5 MB or its name is not UTF-8")
            for path in tree.unmeasured() if language(path) and not policy.excluded_by(path)]


def secrets(tree: Tree) -> list[Finding]:
    found = []
    for path in sorted(tree.changed):
        raw = tree.read(path)
        if raw is None or b"\0" in raw[:4096]:
            continue
        hits = find_secrets(raw.decode("utf-8", "replace"), SURE)
        if hits:
            found.append(Finding("secret", path, len(hits), 0,
                                 ", ".join(f"line {line} ({name})" for name, line in hits[:8])))
    return found


def analyse(tree: Tree, policy: Policy, use_cache: bool = True) -> tuple[list[Finding], Facts]:
    facts, texts = collect(tree, policy, use_cache)
    found = [f for path, fact in facts.items()
             for check in (_file_findings, _function_findings) for f in check(path, fact, policy)]
    edges = import_edges(facts, Resolver(tree.files, tree.read))
    found += [*graph_findings(facts, edges, policy), *_unused_private(facts),
              *duplication(texts, tree.changed, policy), *secrets(tree),
              *unmeasured(tree, policy)]
    disabled = set(policy.items("disabled"))
    return [f for f in found if f.rule not in disabled], facts
