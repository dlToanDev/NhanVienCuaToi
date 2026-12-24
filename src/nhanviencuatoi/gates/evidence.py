"""Derive an honest status from what ran, and write the evidence report."""

import json
import re
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import gitinfo, schema
from ..context import METHOD, build_context
from ..errors import BLOCKED, FAILED, OK, NvcError
from ..governance.branches import check_branch, current_branch
from ..governance.commits import check_range
from ..governance.lint import Scope
from ..governance.lint import run as lint
from ..hashing import sha256
from ..installer import write_atomic
from ..paths import HOME, safe_path
from ..router import APPROVAL_RISKS, MODES, escalate, path_risks
from . import approval
from .runner import run_gates

EVIDENCE = f"{HOME}/evidence"
GOVERNANCE = "governance"
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|e2e|spec)/|\.(test|spec)\.|(^|/)test_|_test\.")


def changed_files(root: Path, base: str | None) -> list[str] | None:
    """Changes since `base`, committed or not, untracked included. None: git cannot tell."""
    current = gitinfo.changed_paths(root)
    if current is None:
        return None
    files = set(current)
    if base:
        out = gitinfo.git(root, "diff", "--name-only", "-z", "--relative", base, "--")
        if out is None:
            return None
        files |= {p for p in out.split("\0") if p}
    return sorted(f for f in files if not f.startswith(f"{HOME}/"))


def content_digest(root: Path, base: str | None) -> str | None:
    """Identifies the code that was checked: the content of every file changed since `base`."""
    files = changed_files(root, base)
    if files is None:
        return None
    parts = [base or gitinfo.revision(root) or ""]
    for name in files:
        path = root / name
        if path.is_symlink():
            state = f"link {path.readlink()}"
        else:
            state = sha256(path.read_bytes()) if path.is_file() else "absent"
        parts.append(f"{name}\0{state}")
    return sha256("\n".join(parts).encode())


def changed_tests(files: Sequence[str]) -> list[str]:
    return [f for f in files if TEST_PATH.search(f)]


def overall_status(commands: Sequence[dict[str, Any]], acceptance: Sequence[dict[str, Any]],
                   blockers: Sequence[str]) -> str:
    """Nothing but a real pass counts as a pass. Clean code alone does not prove behaviour."""
    required = [c["status"] for c in commands if c["required"] and c.get("gate") != GOVERNANCE]
    governance = {c["status"] for c in commands if c.get("gate") == GOVERNANCE}
    if "failed" in {*required, *governance} or any(a["status"] == "failed" for a in acceptance):
        return "failed"
    if blockers or {"blocked", "skipped"} & {*required, *governance} \
            or any(a["status"] == "blocked" for a in acceptance):
        return "blocked"
    if ("passed" not in required or "unverified" in required
            or any(a["status"] != "passed" for a in acceptance)):
        return "unverified"
    return "passed"


def _placeholder(domain: str, status: str, reason: str) -> dict[str, Any]:
    return {"gate": f"(no {domain} gate)", "domain": domain, "required": True, "status": status,
            "argv": [], "exit_code": None, "duration_s": None, "output_ref": None,
            "reason": reason}


def _needed_domains(task: dict[str, Any], config: dict[str, Any]) -> list[str]:
    needed = [] if task["mode"] == "FAST" else ["testing"]
    if task["mode"] == "STRICT" and "security" in task["domains"]:
        needed.append("security")
    return list(dict.fromkeys(needed + config.get("required_domains", {}).get(task["mode"], [])))


def _history(root: Path, base: str | None) -> tuple[list[dict[str, Any]], list[str], str]:
    """Findings for new commits, problems, and why something could not be checked."""
    if gitinfo.revision(root) is None:
        return [], [], ""
    if base and gitinfo.git(root, "merge-base", "--is-ancestor", base, "HEAD") is None:
        return [], ["history was rewritten: the commit the task started from is gone"], ""
    commits = check_range(root, f"{base}..HEAD" if base else "HEAD")["findings"]
    name = current_branch(root)
    if name is None:
        return commits, [], "HEAD is detached, so the branch was not checked"
    return commits, [f"branch {name}: {p}" for p in check_branch(root, name)], ""


def _govern(root: Path, base: str | None, folder: Path) -> dict[str, Any]:
    """Code rules for the change, commit rules for new commits, and the branch name."""
    entry = _placeholder("architecture", "blocked", "") | {
        "gate": GOVERNANCE, "argv": ["nvc", "lint", *(["--base", base] if base else [])]}
    started = time.monotonic()
    try:
        commits, problems, unchecked = _history(root, base)
        code = lint(root, Scope(base=base, cache=False))
    except NvcError as err:
        return entry | {"reason": str(err)}
    bad = [c for c in commits if c["severity"] == "error"]
    status = "failed" if bad or problems else code["status"]
    if unchecked and status == "passed":
        status = "blocked"
    reasons = [f"{f['rule']} {f['path']}" for f in code["findings"]
               if f["severity"] == "error" and f["status"] in ("new", "worse")]
    reasons += [f"commit {c['commit']}: {c['message']}" for c in bad]
    reasons += [*problems, *filter(None, [unchecked])]
    log = folder / "governance.json"
    folder.mkdir(parents=True, exist_ok=True)
    write_atomic(log, (json.dumps({"status": status, "code": code, "commits": commits,
                                   "problems": problems}, indent=1, ensure_ascii=False)
                       + "\n").encode())
    return entry | {
        "status": status, "exit_code": {"passed": OK, "failed": FAILED}.get(status, BLOCKED),
        "duration_s": round(time.monotonic() - started, 3),
        "output_ref": log.relative_to(root).as_posix(), "output_sha256": sha256(log.read_bytes()),
        "reason": "; ".join(reasons[:5]) or None}


def _unlisted(task: dict[str, Any], files: list[str]) -> list[str]:
    """Risky files that nobody listed: the task's own, and those the owner left unfinished."""
    outside = [f for f in files if APPROVAL_RISKS & set(path_risks(f))
               and f not in task["relevant_paths"]]
    blockers = []
    earlier = [f for f in outside if f in task.get("unfinished", ())]
    if earlier:
        blockers.append("risky files were unfinished before this task: " + ", ".join(earlier[:10])
                        + "; leave them alone and tell the user, a person must check them")
    if outside := [f for f in outside if f not in earlier]:
        blockers.append("these files need approval but are not in the task: "
                        + ", ".join(outside[:10]) + "; run nvc prepare --path <file>")
    return blockers


def _review_changes(task: dict[str, Any], files: list[str] | None) -> tuple[list[str], list[str]]:
    """Blockers and risks that follow from what was really changed."""
    if files is None:
        return [], ["changed files are unknown: git is not available for this project"]
    blockers, risks = [], []
    rerouted = escalate(task, files)
    if MODES.index(rerouted["mode"]) > MODES.index(task["mode"]):
        blockers.append(f"changed files raise the mode from {task['mode']} to "
                        f"{rerouted['mode']}; run nvc prepare --path <file>")
    if new := [r for r in rerouted["risk_flags"] if r not in task["risk_flags"]]:
        blockers.append(f"changed files add risks the task does not list: {', '.join(new)}; "
                        "run nvc prepare --path <file>")
    blockers += _unlisted(task, files)
    if tests := changed_tests(files):
        risks.append("tests changed, check they were not weakened: " + ", ".join(tests[:10]))
    return blockers, risks


def _run_configured(root: Path, task: dict[str, Any], config: dict[str, Any], folder: Path
                    ) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Commands, blockers and approvals of the project's own gates."""
    selected = [g for g in config["gates"] if task["mode"] in g.get("modes", MODES)]
    commands: list[dict[str, Any]] = []
    blockers, approvals = [], []
    if approval.gates_approved(root, config):
        approvals.append("gate commands approved")
        commands = run_gates(root, selected, folder)
    elif config["gates"]:
        blockers.append("gate commands are new or changed; a person must run nvc approve --gates")
    covered = {g["domain"] for g in selected if g.get("required", True)}
    excused = config.get("not_applicable", {})
    for domain in _needed_domains(task, config):
        if domain in covered:
            continue
        if domain in excused:
            commands.append(_placeholder(domain, "not_applicable", excused[domain]))
        else:
            commands.append(_placeholder(domain, "blocked", f"no {domain} gate is configured"))
    return commands, blockers, approvals


def verify(root: Path, task: dict[str, Any], assumptions: Sequence[str] = (),
           before_after: Sequence[str] = ()) -> dict[str, Any]:
    schema.validate("task", task)
    config = schema.load("config", safe_path(root, f"{HOME}/config.json"))
    now = datetime.now(UTC)
    run_id = now.strftime("%Y%m%dT%H%M%S%fZ")
    folder = safe_path(root, f"{EVIDENCE}/{run_id}")
    base = task.get("base_revision")

    files = changed_files(root, base)
    blockers, risks = _review_changes(task, files)
    approvals = []
    if task["needs_resolution"]:
        blockers.append("the UI location was never resolved; run nvc feedback resolve")
    if task["approval_required"]:
        if approval.is_approved(root, approval.task_fingerprint(task)):
            approvals.append("task approved by a person at a terminal")
        else:
            blockers.append("a person must approve this task: nvc approve --task-file <file>")
    commands, waiting, agreed = _run_configured(root, task, config, folder)
    commands.append(_govern(root, base, folder))
    blockers += waiting

    results = {c["gate"]: c["status"] for c in commands}
    acceptance = [{"text": a["text"], "gate": a.get("gate"),
                   "status": results.get(a["gate"], "blocked") if a.get("gate") else "unverified"}
                  for a in task["acceptance_criteria"]]
    risks += [f"optional gate {c['gate']}: {c['status']}" for c in commands
              if not c["required"] and c["status"] != "passed"]
    report = {
        "schema_version": 1, "task_id": task["id"], "run_id": run_id,
        "created_at": now.isoformat(timespec="seconds"),
        "revision_before": base, "revision_after": gitinfo.revision(root),
        "mode": task["mode"], "files_changed": files, "acceptance_checks": acceptance,
        "commands": commands, "gate_status": overall_status(commands, acceptance, blockers),
        "blockers": blockers, "risks": risks, "assumptions": list(assumptions),
        "approvals": approvals + agreed, "content_sha256": content_digest(root, base),
        "before_after_refs": _existing(root, before_after),
        "token_metrics": {"status": "estimated", "method": METHOD,
                          "guidance_tokens": build_context(task)["tokens"]["total"]},
    }
    schema.validate("evidence", report)
    folder.mkdir(parents=True, exist_ok=True)  # a gate may have cleaned it up
    write_atomic(folder / "report.json",
                 (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode())
    return report


def _existing(root: Path, references: Sequence[str]) -> list[str]:
    for reference in references:
        if not safe_path(root, reference).is_file():
            raise NvcError(f"before/after file does not exist: {reference}")
    return list(references)
