"""Judge one change against policy, exceptions and accepted debt."""

import re
from collections import Counter
from pathlib import Path
from typing import Any

from ..installer import BASELINE
from . import linters
from .baseline import accepted, moved, parse_baseline
from .documents import document_findings
from .engine import NO_DUPLICATION, NO_STATEMENTS, analyse, count_lines
from .loosening import weaker
from .policy import POLICY, Finding, Policy, expired, language, load_policy, unknown_type
from .tree import Scope, Tree, open_tree

Report = dict[str, Any]
REMEDIES = {
    "file-size": "extract one responsibility into its own file; do not compress lines",
    "file-size-near": "plan the split before adding more",
    "dense-lines": "put one statement on each line",
    "not-measured": "split or simplify it, or exclude it if it is generated",
    "linter-config-changed": "check that no rule became weaker",
    "parse-error": "fix the syntax error",
    "function-size": "extract named steps",
    "function-params": "group related parameters",
    "function-nesting": "return early or extract the inner block",
    "cyclomatic-complexity": "split the branches or use a table",
    "cognitive-complexity": "flatten the control flow",
    "unused-import": "remove the import",
    "dead-code": "remove it",
    "unreferenced-module": "remove the file, or ignore this if a framework loads it",
    "duplication": "share the code if both copies change together",
    "blanket-suppression": "fix the cause, or name the exact rule with a reason",
    "circular-dependency": "move the shared part to a module both can import",
    "layer-violation": "go through a service or API client",
    "secret": "remove it, rotate it, and load it from the environment",
    "map-stale": "run nvc map scan and commit the map",
    "map-outdated": "run nvc map scan when convenient",
    "feature-map-broken": f"correct the path in {POLICY.replace('governance', 'maps/features')}",
    "feature-unmapped": "add the page to maps/features.json",
    "feature-unchecked": "check whether its documents and tests still describe the code",
    "memory-stale": "check the entry; add it again if still true, otherwise delete the line",
    "policy-loosened": "a person must review it: nvc approve --governance",
    "exception-expired": "fix the violation or have a person renew the exception",
    "exception-invalid": "add the compensating test it names",
    "exception-unused": "remove the exception"}
_ALL = ("file-size", "dense-lines", "duplication")
_CODE = ("unused-import", "blanket-suppression", "circular-dependency", "layer-violation")
_PYTHON = ("dead-code", "function metrics")
_TOOL_CONFIG = re.compile(r"(^|/)(\.eslintrc[^/]*|eslint\.config\.\w+|\.?oxlintrc\.json|"
                          r"biome\.jsonc?|\.?ruff\.toml|\.flake8|\.?mypy\.ini|\.?pylintrc|tsconfig[^/]*\.json)$")
_METRIC_RULES = {"function-size", "function-params", "function-nesting", "cyclomatic-complexity",
                 "cognitive-complexity"}


def _judge(finding: Finding, policy: Policy, entries: list[dict[str, Any]], tree: Tree,
           names: dict[str, str]) -> Report:
    exception = policy.exception_for(finding)
    old = accepted(entries, finding, names)
    if old is not None:
        old = _debt(tree, finding, old, names)
    if old is not None and finding.value <= old:
        status = "improved" if finding.value < old else "baseline"
    elif exception:
        status = "excepted"
    else:
        status = "new" if old is None else "worse"
    evidence = finding.evidence
    if old is not None and finding.path in names:
        evidence += f"; renamed from {names[finding.path]}, run nvc baseline update"
    return {"rule": finding.rule, "path": finding.path, "symbol": finding.symbol,
            "status": status, "severity": finding.severity, "value": finding.value,
            "threshold": finding.threshold, "baseline": old, "evidence": evidence,
            "remediation": REMEDIES.get(finding.rule, "follow the linter's advice"),
            "exception": {k: exception[k] for k in ("owner", "reason", "expires")}
            if exception and status == "excepted" else None}


def _exception_findings(policy: Policy, found: list[Finding], tree: Tree, everything: bool
                        ) -> list[Finding]:
    result = []
    for item in policy.items("exceptions"):
        covered = [f for f in found if (f.rule, f.path) == (item["rule"], item["path"])]
        touches = (item["path"], POLICY)
        if expired(item) and covered:
            result.append(Finding("exception-expired", item["path"], 1, 0,
                                  f"{item['rule']}: expired {item['expires']}, "
                                  f"owner {item['owner']}", touches=touches))
        if missing := [t for t in item["tests"] if tree.read(t) is None]:
            result.append(Finding("exception-invalid", item["path"], 1, 0,
                                  "missing test " + ", ".join(missing), touches=touches))
        if not covered and everything:
            result.append(Finding("exception-unused", item["path"], 1, 0, item["rule"], "warning",
                                  touches=touches))
    return result


def _not_run(check: str, name: str, disabled: set[str]) -> str:
    """Why a check did not run for a language, or an empty string."""
    parts = _METRIC_RULES if check == "function metrics" else {check}
    if off := sorted(parts & disabled):
        return "disabled by policy: " + ", ".join(off)
    scripts = check in _CODE and name in ("typescript", "vue", "svelte")
    runs = {"file-size": True, "dense-lines": name not in NO_STATEMENTS,
            "duplication": name not in NO_DUPLICATION,
            "unused-import": name in ("python", "typescript")}.get(
                check, scripts or name == "python")
    return "" if runs else "no built-in analyser; add a linter to the policy"


def _checks(files: set[str], judged: list[Report], policy: Policy) -> list[dict[str, str]]:
    failing = {(j["rule"] if j["rule"] not in _METRIC_RULES else "function metrics",
                language(j["path"])) for j in judged if _fails(j)}
    disabled = set(policy.items("disabled"))
    rows = []
    for name in sorted({lang for f in files if (lang := language(f))}):
        for check in (*_ALL, *_CODE, *_PYTHON):
            detail = _not_run(check, name, disabled)
            status = "NOT_RUN" if detail else "FAIL" if (check, name) in failing else "PASS"
            rows.append({"check": check, "language": name, "status": status, "detail": detail})
    unknown = {s for f in files if (s := unknown_type(f))}
    return rows + [{"check": "file-size", "language": suffix, "status": "NOT_RUN",
                    "detail": "unknown file type"}
                   for suffix in sorted(unknown)]


def _tools(tree: Tree) -> list[Finding]:
    """Changed settings of other tools. Whether they became weaker needs a person."""
    return [Finding("linter-config-changed", path, 1, 0, "settings of a checking tool", "warning")
            for path in sorted(tree.changed)
            if _TOOL_CONFIG.search(path) and tree.read_ref(path) is not None]


def _debt(tree: Tree, finding: Finding, old: float, names: dict[str, str]) -> float:
    """A file that already became smaller may not grow back to its old size."""
    if finding.rule != "file-size" or finding.path not in tree.changed:
        return old
    before = tree.read_ref(names.get(finding.path, finding.path)) or tree.read_ref(finding.path)
    return old if before is None else min(old, count_lines(before.decode("utf-8", "replace")))


def _fails(item: Report) -> bool:
    return item["severity"] == "error" and item["status"] in ("new", "worse")


def _linters(root: Path, policy: Policy, scope: Scope) -> tuple[list[dict[str, str]],
                                                                list[Finding], bool]:
    if scope.staged:  # a linter reads the working tree, which may differ from the commit
        return [{"check": i["id"], "language": ",".join(i["languages"]), "status": "NOT_RUN",
                 "detail": "not part of the staged check; run nvc lint"}
                for i in policy.items("linters")], [], False
    checks, found = linters.run_linters(root, policy)
    return checks, found, any(c["status"] != "PASS" for c in checks)


def run(root: Path, scope: Scope = Scope()) -> Report:  # noqa: B008  frozen, no shared state
    tree = open_tree(root, scope)
    policy = load_policy(root, tree.read)
    found, facts = analyse(tree, policy, scope.cache)
    checks, extra, blocked = _linters(root, policy, scope)
    found += extra + document_findings(tree, policy)
    found += _tools(tree) + _exception_findings(policy, found, tree, scope.everything)
    if not scope.everything:
        found = [f for f in found if f.in_scope(tree.changed)]
    agreed = []
    for change, serious in weaker(tree, policy):
        if linters.approved(root, change.fingerprint):
            agreed.append(change.text)
        else:
            found.append(Finding("policy-loosened", change.path, 1, 0, change.text,
                                 "error" if serious else "warning"))
    entries = parse_baseline(tree.read(BASELINE))
    names = moved(tree, entries)
    judged = [_judge(f, policy, entries, tree, names) for f in found]
    judged.sort(key=lambda j: (not _fails(j), j["severity"], j["path"], j["rule"]))
    for check in checks:
        if any(_fails(j) and j["rule"].startswith(f"{check['check']}:") for j in judged):
            check["status"] = "FAIL"
    measured = {p for p in tree.changed & set(tree.files) if p in facts or unknown_type(p)}
    summary = Counter(f"{j['status']} {j['severity']}" for j in judged)
    return {"schema_version": 1,
            "status": ("failed" if any(map(_fails, judged)) else "blocked" if blocked
                       else "passed"),
            "scope": {"mode": scope.mode, "ref": tree.ref, "files": len(tree.changed)},
            "summary": dict(sorted(summary.items())), "findings": judged,
            "checks": _checks(measured, judged, policy) + checks,
            "excluded": [{**e, "files": sum(policy.excluded_by(f) == e["pattern"]
                                            for f in tree.files)}
                         for e in policy.items("exclude")],
            "approved": agreed}


def pending(root: Path, base: str | None = None) -> list[tuple[str, str]]:
    """What a person is asked to approve: (fingerprint, description)."""
    tree = open_tree(root, Scope(base=base))
    policy = load_policy(root)
    return ([(c.fingerprint, f"{c.path}: {c.text}") for c, serious in weaker(tree, policy)
             if serious]
            + [(linters.fingerprint(i), "run linter: " + " ".join(i["argv"]))
               for i in policy.items("linters")])


def fingerprints(root: Path) -> list[str]:
    return [f for f, _ in pending(root)]


def room(root: Path, paths: list[str]) -> list[str]:
    """How much space the files of a task still have."""
    policy = load_policy(root)
    result = []
    for path in paths:
        target = root / path
        if language(path) and target.is_file() and not target.is_symlink():
            kind = policy.kind(path)
            size = len(target.read_text("utf-8", "replace").splitlines())
            full = "; full, extract instead of adding" if size >= kind.limit else ""
            result.append(f"{path}: {kind.name}, {size}/{kind.limit} lines{full}")
    return result


__all__ = ["Scope", "fingerprints", "pending", "room", "run"]
