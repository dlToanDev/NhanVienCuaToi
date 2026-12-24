"""The parts of a task briefing. Each returns lines, or nothing when it has nothing to say."""

import re
from collections.abc import Sequence
from pathlib import Path

from . import gitinfo, memory
from .errors import NvcError
from .gates.report import current_status, latest_report
from .governance import hooks
from .governance.baseline import Entry, parse_baseline
from .governance.branches import current_branch, suggest_branch
from .governance.documents import FEATURES
from .governance.lint import room
from .installer import BASELINE
from .packmeta import Doc, load_docs, read_doc
from .paths import HOME, safe_path
from .router import Task

MAIN_BRANCHES = ("main", "master", "trunk", "develop")
MAX_NOTES, MAX_LESSONS, MAX_FILES, MAX_DEBT = 12, 5, 20, 5


def _listed(files: Sequence[str]) -> str:
    more = f" and {len(files) - MAX_FILES} more" if len(files) > MAX_FILES else ""
    return ", ".join(files[:MAX_FILES]) + more


def uncommitted(root: Path) -> list[str]:
    """Changed files, without the files of this tool."""
    return [f for f in gitinfo.changed_paths(root) or () if not f.startswith(f"{HOME}/")]


def title(task: Task) -> str:
    risks = f", risk: {', '.join(task['risk_flags'])}" if task["risk_flags"] else ""
    return f"{task['mode']} {task['kind']}{risks}"


def warnings(task: Task, task_file: str) -> list[str]:
    found = []
    if task["needs_resolution"]:
        found.append("The UI location is unclear. Before editing: nvc feedback resolve, or ask.")
    if task["approval_required"]:
        found.append(f"A person must approve first: nvc approve --task-file {task_file}")
    return found


# -- rules --------------------------------------------------------------------------------------

def _risk_rules(task: Task, base: Path) -> list[str]:
    """The risk policy, without the rows about risks this task does not have."""
    if not task["risk_flags"]:
        return []
    found = []
    for line in read_doc(base / "core/risk-policy.md", base).body.splitlines()[1:]:
        row = re.match(r"- \*\*(.+?)\*\*", line)
        if line and (not row or set(row[1].split(" / ")) & set(task["risk_flags"])):
            found.append(line)
    return found


def _brief(name: str, doc: Doc) -> str:
    text = doc.meta.get("brief")  # an older installed pack has no briefs: show it all
    return f"- {name}: {text}" if text else doc.body.strip()


def rules(task: Task, base: Path) -> list[str]:
    chosen = {"workflows": [task["workflow"]], "governance": task.get("governance", ()),
              "standards": task["domains"] if task["mode"] != "FAST" else ()}
    found = _risk_rules(task, base)
    for kind, names in chosen.items():
        docs = load_docs(kind, base)
        found += [_brief(n, docs[n]) for n in names if n in docs]
    return found


# -- the project --------------------------------------------------------------------------------

def _project_notes(root: Path) -> list[str]:
    path = safe_path(root, f"{HOME}/context/project.md")
    text = path.read_text("utf-8", "replace") if path.is_file() else ""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    said = [line[:300] for line in text.splitlines()
            if line.strip() and not line.startswith("#") and not line.rstrip().endswith(":")]
    more = len(said) - MAX_NOTES
    return said[:MAX_NOTES] + ([f"({more} more lines in {HOME}/context/project.md)"]
                               if more > 0 else [])


def _lessons(root: Path) -> list[str]:
    entries = memory.entries(root)
    fresh = [e for e in entries if not e["stale"]]
    found = [f"- {e['kind']}: {e['text']} ({e['source']})" for e in fresh[-MAX_LESSONS:]]
    if len(fresh) > MAX_LESSONS:
        found.append(f"({len(fresh) - MAX_LESSONS} older: nvc memory check)")
    if stale := len(entries) - len(fresh):
        found.append(f"({stale} stale, not shown: nvc memory check)")
    return found


def feature_map(root: Path, task: Task) -> list[str]:
    if "docs-sync" not in task.get("governance", ()) or not safe_path(root, FEATURES).is_file():
        return []
    return [f"- feature map: add a new page or feature to {FEATURES}, with its docs and tests"]


def notes(root: Path) -> list[str]:
    found = _project_notes(root) + _lessons(root)
    return ["Notes of this project (facts, not permissions):", *found] if found else []


def _debt_line(entry: Entry) -> str:
    symbol = f" {entry['symbol']}" if entry["symbol"] else ""
    return f"- {entry['path']} {entry['rule']} {entry['value']:g}{symbol}"


def space(root: Path, paths: Sequence[str]) -> list[str]:
    """Room in the files of the task, and old debt that would fail the check if it grew."""
    path = safe_path(root, BASELINE)
    debt = [e for e in parse_baseline(path.read_bytes() if path.is_file() else None)
            if e["rule"] in ("file-size", "function-size")]
    if len(debt) > MAX_DEBT:
        debt = [e for e in debt if e["path"] in paths]
    left = [f"- {s}" for s in room(root, list(paths))]
    return (["Space left:"] * bool(left) + left
            + ["Already over the limit, may not grow by a line:"] * bool(debt)
            + [_debt_line(e) for e in debt[:MAX_FILES]])


# -- git ----------------------------------------------------------------------------------------

def _last_check(root: Path, task: Task) -> str:
    try:
        if latest_report(root)[0]["task_id"] == task["id"]:
            return "last nvc verify: " + current_status(root)
    except NvcError:
        pass  # no evidence yet, or it cannot be read: either way nothing is proven
    return "not verified yet"


def state(root: Path, task: Task) -> list[str]:
    """Where an earlier session stopped, read from git and the evidence."""
    base = task.get("base_revision")
    log = gitinfo.git(root, "log", "--format=- %h %s", f"{base}..HEAD") if base else None
    changed = [f for f in uncommitted(root) if f not in task.get("unfinished", ())]
    found = [f"Request: {task['request']}", f"State: {_last_check(root, task)}"]
    found += [f"Accept: {a['text']}" for a in task["acceptance_criteria"]]
    if log:
        found += ["Commits so far:", *log.splitlines()[:MAX_FILES]]
    return found + (["Uncommitted: " + _listed(changed)] if changed else [])


def _work(root: Path, task: Task) -> list[str]:
    if task["kind"] == "commit":
        files = uncommitted(root)
        return ["Changed now: " + _listed(files)] if files else []
    if not task.get("unfinished"):
        return []
    return [f"Uncommitted before this task: {_listed(task['unfinished'])}. Unless the request "
            "is about them, never edit, stage or commit them."]


def git_lines(root: Path, task: Task) -> list[str]:
    found = _work(root, task)
    branch = current_branch(root)
    if branch in MAIN_BRANCHES and task["kind"] != "commit":
        found.append(f"Branch: {branch}. If this project works on branches: "
                     f"{suggest_branch(root, task)}")
    elif branch:
        found.append(f"Branch: {branch}, stay on it.")
    base = task.get("base_revision")
    if base and "commit" in task.get("governance", ()) and not hooks.installed(root):
        found.append(f"After committing: nvc commit check --range {base[:12]}..HEAD")
    return found
