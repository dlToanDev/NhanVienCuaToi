"""Judge one change against policy, exceptions and accepted debt."""

import os
from collections import Counter
from pathlib import Path
from typing import Any

from ..gates import approval
from ..installer import BASELINE
from . import linters
from .baseline import accepted, parse_baseline
from .documents import document_findings
from .engine import analyse
from .loosening import weaker
from .policy import POLICY, Finding, Policy, expired, language, load_policy
from .tree import Scope, Tree, open_tree

Report = dict[str, Any]
REMEDIES = {
    "file-size": "extract one responsibility into its own file; do not compress lines",
    "file-size-near": "plan the split before adding more",
    "dense-lines": "put one statement on each line",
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
_METRIC_RULES = {"function-size", "function-params", "function-nesting", "cyclomatic-complexity",
                 "cognitive-complexity"}


def _judge(finding: Finding, policy: Policy, entries: list[dict[str, Any]], tree: Tree) -> Report:
    exception = policy.exception_for(finding)
    old = accepted(entries, finding, tree.renamed)
    if old is not None and finding.value <= old:
        status = "improved" if finding.value < old else "baseline"
    elif exception:
        status = "excepted"
    else:
        status = "new" if old is None else "worse"
    evidence = finding.evidence
    if old is not None and finding.path in tree.renamed:
        evidence += f"; renamed from {tree.renamed[finding.path]}, run nvc baseline update"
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


def _approved(root: Path, fingerprint: str) -> bool:
    listed = os.environ.get("NVC_APPROVED_GOVERNANCE", "").replace(",", " ").split()
    return fingerprint in listed or approval.is_approved(root, fingerprint)


def _checks(files: set[str], judged: list[Report], policy: Policy) -> list[dict[str, str]]:
    failing = {(j["rule"] if j["rule"] not in _METRIC_RULES else "function metrics",
                language(j["path"])) for j in judged if _fails(j)}
    disabled = set(policy.items("disabled"))
    rows = []
    for name in sorted({lang for f in files if (lang := language(f))}):
        for check in (*_ALL, *_CODE, *_PYTHON):
            supported = (check in _ALL or name == "python"
                         or (check in _CODE and name in ("typescript", "vue", "svelte")))
            detail = ""
            if check in disabled:
                status, detail = "NOT_RUN", "disabled by policy"
            elif not supported:
                status, detail = "NOT_RUN", "no built-in analyser; add a linter to the policy"
            else:
                status = "FAIL" if (check, name) in failing else "PASS"
            rows.append({"check": check, "language": name, "status": status, "detail": detail})
    return rows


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
    found += _exception_findings(policy, found, tree, scope.everything)
    if not scope.everything:
        found = [f for f in found if f.in_scope(tree.changed)]
    agreed = []
    for change, serious in weaker(tree, policy):
        if _approved(root, change.fingerprint):
            agreed.append(change.text)
        else:
            found.append(Finding("policy-loosened", change.path, 1, 0, change.text,
                                 "error" if serious else "warning"))
    entries = parse_baseline(tree.read(BASELINE))
    judged = [_judge(f, policy, entries, tree) for f in found]
    judged.sort(key=lambda j: (not _fails(j), j["severity"], j["path"], j["rule"]))
    for check in checks:
        if any(_fails(j) and j["rule"].startswith(f"{check['check']}:") for j in judged):
            check["status"] = "FAIL"
    summary = Counter(f"{j['status']} {j['severity']}" for j in judged)
    return {"schema_version": 1,
            "status": ("failed" if any(map(_fails, judged)) else "blocked" if blocked
                       else "passed"),
            "scope": {"mode": scope.mode, "ref": tree.ref, "files": len(tree.changed)},
            "summary": dict(sorted(summary.items())), "findings": judged,
            "checks": _checks(tree.changed & set(facts), judged, policy) + checks,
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
