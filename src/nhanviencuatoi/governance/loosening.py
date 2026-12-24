"""Find policy or baseline changes that make the rules weaker. A person must approve those."""

import json
from dataclasses import dataclass
from typing import Any

from ..hashing import sha256
from ..installer import BASELINE
from .baseline import accepted, moved, parse_baseline
from .documents import CONFIG
from .policy import CEILING, POLICY, Finding, Policy, parse_policy
from .tree import Tree


@dataclass(frozen=True)
class Change:
    text: str
    path: str = POLICY
    serious: bool = False  # needs approval even in a project's first policy

    @property
    def fingerprint(self) -> str:
        return sha256(f"governance:{self.path}:{self.text}".encode())


def _added(old: Policy, new: Policy, key: str) -> list[Any]:
    return [i for i in new.items(key) if i not in old.items(key)]


def _show(item: Any) -> str:
    return json.dumps(item, ensure_ascii=False, sort_keys=True)


def _weaker_policy(old: Policy, new: Policy) -> list[Change]:
    changes = [Change(f"limit {k}: {old.limits[k]} -> {v}") for k, v in new.limits.items()
               if v > old.limits[k]]
    changes += [Change(f"metric {k}: {old.metrics[k]:g} -> {v:g}") for k, v in new.metrics.items()
                if v > old.metrics[k]]
    changes += [Change(f"rule disabled: {r}", serious=r == "file-size")
                for r in _added(old, new, "disabled")]
    changes += [Change(f"exclusion: {_show(e)}") for e in _added(old, new, "exclude")]
    changes += [Change(f"exception: {_show(e)}",
                       serious=e["rule"] == "file-size" and e["max"] > CEILING)
                for e in _added(old, new, "exceptions")]
    changes += [Change(f"file kind: {_show(k)}") for k in _added(old, new, "kinds")]
    kept = [k for k in new.items("kinds") if k in old.items("kinds")]
    if kept != old.items("kinds"):  # the first match wins, so the order matters
        changes.append(Change(f"file kinds removed or reordered: {_show(new.items('kinds'))}"))
    changes += [Change(f"no longer an error: {r}") for r in _added(new, old, "errors")]
    changes += [Change(f"linter removed or changed: {i['id']}")
                for i in _added(new, old, "linters")]
    if old.data.get("branches") != new.data.get("branches"):
        changes.append(Change(f"branch rules: {_show(new.data.get('branches'))}"))
    return changes


def _weaker_baseline(tree: Tree, before: bytes | None) -> list[Change]:
    now = parse_baseline(tree.read(BASELINE))
    if before is None:
        return [Change(f"first baseline accepts {len(now)} violations", BASELINE)] if now else []
    known = parse_baseline(before)
    names = moved(tree, known)
    changes = []
    for entry in now:
        rule, path, symbol = entry["rule"], entry["path"], entry["symbol"]
        old = accepted(known, Finding(rule, path, 0, 0, "", symbol=symbol), names)
        if old is None or entry["value"] > old:
            name = f"{rule} {path}" + (f" ({symbol})" if symbol else "")
            changes.append(Change(f"debt raised: {name}: {old or 0:g} -> {entry['value']:g}",
                                  BASELINE))
    return changes


def _scan(raw: bytes | None) -> tuple[set[str], set[str]]:
    try:
        options = json.loads(raw or b"{}").get("scan", {})
        return set(options.get("include", ())), set(options.get("exclude", ()))
    except (ValueError, AttributeError, TypeError):
        return set(), set()


def _narrower_scan(tree: Tree) -> list[Change]:
    """The map check only sees what the scan covers."""
    before = tree.read_ref(CONFIG)
    if before is None:
        return []
    (include, exclude), (new_include, new_exclude) = _scan(before), _scan(tree.read(CONFIG))
    if new_exclude <= exclude and (not new_include or (include and include <= new_include)):
        return []
    return [Change(f"map scan covers less: include {sorted(new_include)}, "
                   f"exclude {sorted(new_exclude)}", CONFIG)]


def _hidden(tree: Tree) -> list[Change]:
    """Rules that Git ignores can change without anybody seeing it."""
    if not tree.in_git or tree.staged:
        return []
    return [Change("Git ignores this file, so nobody can review its changes", path, serious=True)
            for path in (POLICY, BASELINE)
            if (tree.root / path).is_file() and path not in tree.files]


def weaker(tree: Tree, policy: Policy) -> list[tuple[Change, bool]]:
    """Each change, and whether it blocks until approved. A first policy only warns."""
    result = [(c, True) for c in _hidden(tree) + _narrower_scan(tree)]
    before, debt = tree.read_last(POLICY), tree.read_last(BASELINE)
    for path, old in ((POLICY, before), (BASELINE, debt)):
        if old is not None and tree.read(path) is None:
            result.append((Change("deleted", path), True))
    if before is None or tree.read(POLICY) is not None:
        changes = _weaker_policy(parse_policy(before), policy)
        if tree.incoming and not _weaker_policy(parse_policy(tree.read_incoming(POLICY)), policy):
            changes = []  # it arrives with the merge and was judged there
        result += [(c, c.serious or before is not None) for c in changes]
    changes = _weaker_baseline(tree, debt)
    if tree.incoming and not _weaker_baseline(tree, tree.read_incoming(BASELINE)):
        changes = []
    return result + [(c, debt is not None) for c in changes]
