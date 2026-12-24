"""Start, widen or resume a task with one short answer: only what this task needs, once."""

import json
from collections.abc import Sequence
from pathlib import Path

from . import briefing, gitinfo, router, schema
from .errors import NvcError
from .governance import hooks
from .installer import write_atomic
from .packmeta import load_docs
from .paths import HOME, safe_path
from .resources import pack_root

TASK_FILE = f"{HOME}/task.json"
GUIDES = ("governance", "standards", "workflows", "skills", "roles")
Criteria = Sequence[dict[str, str]]


def pack_of(root: Path) -> Path:
    installed = root / HOME / "pack"
    return installed if installed.is_dir() else pack_root()


def load_task(root: Path, name: str | None = None) -> router.Task:
    path = Path(name) if name else safe_path(root, TASK_FILE)
    if not path.is_file():
        raise NvcError(f"{path.name} not found" if name
                       else 'no task here; start with: nvc prepare "<request>"')
    return schema.load("task", path)


def save_task(root: Path, task: router.Task) -> None:
    schema.validate("task", task)
    path = safe_path(root, TASK_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, (json.dumps(task, indent=2, ensure_ascii=False) + "\n").encode())


def show(root: Path, names: Sequence[str]) -> str:
    """Full text of named guides, for the rare task that needs more than the brief."""
    base, parts = pack_of(root), []
    for name in names:
        kind, _, item = name.partition("/")
        docs = load_docs(kind, base) if kind in GUIDES else {}
        if item not in docs:
            raise NvcError(f"unknown guide {name!r}; use <kind>/<name>, "
                           f"with kind one of {', '.join(GUIDES)}")
        parts.append(docs[item].body)
    return "\n".join(parts)


def render(root: Path, task: router.Task, resumed: bool = False) -> str:
    lines = [briefing.title(task), *(briefing.state(root, task) if resumed else ()),
             *briefing.warnings(task, TASK_FILE), *briefing.git_lines(root, task),
             *briefing.notes(root), *briefing.rules(task, pack_of(root)),
             *briefing.feature_map(root, task)]
    if task["kind"] != "commit":
        lines += briefing.space(root, task["relevant_paths"])
    if task["selected_skills"] and task["mode"] != "FAST":
        lines.append("Step by step, only if unsure: nvc context --show "
                     f"skills/{task['selected_skills'][0]}")
    lines.append("The commit hook checks code rules and updates the map, so run this once, before "
                 "the last commit: nvc verify" if hooks.installed(root)
                 else "When done, before committing: nvc verify")
    return "\n".join(lines) + "\n"


def added(root: Path, old: router.Task, new: router.Task) -> str:
    """Only what `new` needs beyond `old`; the rest was printed before."""
    def needs(task: router.Task) -> list[str]:
        return [*briefing.warnings(task, TASK_FILE), *briefing.rules(task, pack_of(root)),
                *briefing.feature_map(root, task), *briefing.space(root, task["relevant_paths"])]

    known = set(needs(old))
    lines = [line for line in needs(new) if line not in known]
    before, after = briefing.title(old), briefing.title(new)
    if not lines and before == after:
        return f"{after}: nothing new\n"
    return "\n".join([after if before == after else f"{before} -> {after}", "Also:", *lines]) + "\n"


def widen(task: router.Task, paths: Sequence[str], accept: Criteria = ()) -> router.Task:
    """Mode, risks and approval can only grow; the starting point stays."""
    known = task["acceptance_criteria"]
    new = router.escalate(task | {
        "acceptance_criteria": [*known, *(a for a in accept if a not in known)]}, paths)
    return new | {k: task[k] for k in ("base_revision", "unfinished") if k in task}


def _begin(root: Path, request: str, paths: Sequence[str], accept: Criteria) -> router.Task:
    head, changed = gitinfo.revision(root), briefing.uncommitted(root)
    if safe_path(root, TASK_FILE).is_file():
        old = load_task(root)
        if old["request"] == request.strip() and old.get("base_revision") == head:
            return widen(old, paths, accept)
    task = router.route(request, paths, accept)
    task["base_revision"] = head
    task["unfinished"] = [] if task["kind"] == "commit" else changed
    return task


def prepare(root: Path, request: str | None, paths: Sequence[str] = (),
            accept: Criteria = ()) -> str:
    """Write the task file and say what matters."""
    if request is not None:
        task = _begin(root, request, paths, accept)
        text = render(root, task)
    else:
        old = load_task(root)
        if not paths and not accept:
            return render(root, old, resumed=True)
        task = widen(old, paths, accept)
        text = added(root, old, task)
    save_task(root, task)
    return text
