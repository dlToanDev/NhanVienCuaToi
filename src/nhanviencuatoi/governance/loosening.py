"""Find policy or baseline changes that make the rules weaker. A person must approve those."""

import json
from dataclasses import dataclass
from typing import Any

from ..hashing import sha256
from ..installer import BASELINE
from .baseline import parse_baseline
from .policy import CEILING, POLICY, Policy, parse_policy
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
    changes += [Change(f"no longer an error: {r}") for r in _added(new, old, "errors")]
    changes += [Change(f"linter removed or changed: {i['id']}")
                for i in _added(new, old, "linters")]
    if old.data.get("branches") != new.data.get("branches") and new.data.get("branches"):
        changes.append(Change(f"branch rules: {_show(new.data['branches'])}"))
    return changes


def _weaker_baseline(tree: Tree) -> list[Change]:
    before = tree.read_ref(BASELINE)
    now = parse_baseline(tree.read(BASELINE))
    if before is None:
        return [Change(f"first baseline accepts {len(now)} violations", BASELINE)] if now else []
    known = {(e["rule"], e["path"], e["symbol"]): e["value"] for e in parse_baseline(before)}
    changes = []
    for entry in now:
        rule, path, symbol = entry["rule"], entry["path"], entry["symbol"]
        old = known.get((rule, path, symbol), known.get((rule, tree.renamed.get(path), symbol)))
        if old is None or entry["value"] > old:
            name = f"{rule} {path}" + (f" ({symbol})" if symbol else "")
            changes.append(Change(f"debt raised: {name}: {old or 0:g} -> {entry['value']:g}",
                                  BASELINE))
    return changes


def weaker(tree: Tree, policy: Policy) -> list[tuple[Change, bool]]:
    """Each change, and whether it blocks until approved. A first policy only warns."""
    before = tree.read_ref(POLICY)
    first_policy, first_baseline = before is None, tree.read_ref(BASELINE) is None
    changes = _weaker_policy(parse_policy(before), policy)
    return ([(c, c.serious or not first_policy) for c in changes]
            + [(c, not first_baseline) for c in _weaker_baseline(tree)])
