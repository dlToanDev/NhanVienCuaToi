"""Accepted debt of an existing project. It can shrink by itself; only a person can grow it."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import gitinfo, schema
from ..errors import BLOCKED, NvcError
from ..installer import BASELINE, write_atomic
from ..paths import safe_path
from .engine import analyse
from .linters import run_linters
from .policy import METRICS, Finding, load_policy
from .tree import Scope, Tree, open_tree

_CODE_RULES = {"file-size", "dense-lines", "unused-import", "dead-code", "unreferenced-module",
               "circular-dependency", "layer-violation", "blanket-suppression", "parse-error",
               *METRICS}
Entry = dict[str, Any]


def is_debt(rule: str) -> bool:
    """Secrets, stale documents and policy problems are never accepted as debt."""
    return rule in _CODE_RULES or ":" in rule


def parse_baseline(raw: bytes | None) -> list[Entry]:
    if raw is None:
        return []
    try:
        data = json.loads(raw)
    except ValueError as err:
        raise NvcError(f"cannot read {BASELINE}: {err}") from None
    schema.validate("governance-baseline", data)
    return data["entries"]  # type: ignore[no-any-return]


def _same(entry: Entry, finding: Finding, path: str, renamed: dict[str, str]) -> bool:
    if entry["rule"] != finding.rule:
        return False
    if finding.rule == "circular-dependency":  # a smaller cycle inside a known one is not new
        members = (finding.symbol or "").split()
        known = set((entry["symbol"] or "").split())
        return all(m in known or renamed.get(m) in known for m in members)
    return bool(entry["path"] == path and entry["symbol"] == finding.symbol)


def accepted(entries: list[Entry], finding: Finding, renamed: dict[str, str]) -> float | None:
    if not is_debt(finding.rule):
        return None
    paths = [finding.path, renamed.get(finding.path, finding.path)]
    return next((e["value"] for path in paths for e in entries if _same(e, finding, path, renamed)),
                None)


def moved(tree: Tree, entries: list[Entry]) -> dict[str, str]:
    """Renames in this change, and earlier ones the baseline has not caught up with."""
    present = set(tree.files)
    paths = {p for e in entries for p in (e["path"], *(
        (e["symbol"] or "").split() if e["rule"] == "circular-dependency" else ()))}
    if paths <= present | set(tree.renamed.values()):
        return tree.renamed
    since = tree.last_change(BASELINE)
    return tree.renames_since(since) if since else tree.renamed


def _measure(root: Path) -> tuple[Tree, list[Finding]]:
    tree = open_tree(root, Scope(everything=True))
    policy = load_policy(root)
    found, _ = analyse(tree, policy, use_cache=False)
    checks, extra = run_linters(root, policy)
    if broken := [c for c in checks if c["status"] != "PASS"]:
        raise NvcError("the baseline would be incomplete, these linters did not run: "
                       + ", ".join(f"{c['check']} ({c['detail']})" for c in broken), BLOCKED)
    return tree, [f for f in found + extra
                  if is_debt(f.rule) and policy.exception_for(f) is None]


def _save(root: Path, findings: list[tuple[Finding, float]]) -> list[Entry]:
    entries = [{"rule": f.rule, "path": f.path, "symbol": f.symbol, "value": value}
               for f, value in findings]
    entries.sort(key=lambda e: (e["path"], e["rule"], e["symbol"] or ""))
    data = {"schema_version": 1, "created_at": datetime.now(UTC).date().isoformat(),
            "revision": gitinfo.revision(root), "entries": entries}
    schema.validate("governance-baseline", data)
    target = safe_path(root, BASELINE)
    target.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(target, (json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode())
    return entries


def create(root: Path) -> list[Entry]:
    if safe_path(root, BASELINE).exists():
        raise NvcError(f"{BASELINE} already exists; nvc baseline update can only lower it")
    return _save(root, [(f, f.value) for f in _measure(root)[1]])


def update(root: Path) -> tuple[int, int]:
    """Drop resolved debt and lower improved values. Returns (before, after) counts."""
    path = safe_path(root, BASELINE)
    if not path.exists():
        raise NvcError("no baseline here; run nvc baseline create")
    entries = parse_baseline(path.read_bytes())
    tree, findings = _measure(root)
    names = moved(tree, entries)
    known = [(f, min(old, f.value)) for f in findings
             if (old := accepted(entries, f, names)) is not None]
    return len(entries), len(_save(root, known))
