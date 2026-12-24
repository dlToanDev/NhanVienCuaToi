"""The short answer of `nvc verify`: the status, and only what still needs work."""

import json
from pathlib import Path
from typing import Any

from .. import gitinfo
from ..governance import hooks
from ..mapping import graph as maps
from ..mapping.scanner import rescan
from ..paths import HOME, safe_path
from .evidence import GOVERNANCE

TAIL_LINES, TAIL_CHARS, MAX_ROWS = 25, 1200, 10


def refresh_map(root: Path, scan: dict[str, Any]) -> bool:
    """Scan again when code files came or went. An edited file keeps the map usable."""
    if not (root / maps.GRAPH).exists():
        return False
    include, exclude = scan.get("include", ()), scan.get("exclude", ())
    state = maps.check_map(root, maps.load_raw(root), include, exclude)
    if not state["missing_files"] and not state["new_files"]:
        return False
    maps.save_graph(root, rescan(root, include, exclude))
    return True


def _tail(root: Path, reference: str) -> list[str]:
    text = safe_path(root, reference).read_text("utf-8", "replace").rstrip()
    lines = text[-TAIL_CHARS:].splitlines()[-TAIL_LINES:]
    return [f"  {line}" for line in lines]


def _limited(rows: list[str]) -> list[str]:
    more = len(rows) - MAX_ROWS
    return rows[:MAX_ROWS] + ([f"  ... {more} more: nvc lint"] if more > 0 else [])


def _finding(item: dict[str, Any]) -> str:
    name = item["path"] + (f" ({item['symbol']})" if item["symbol"] else "")
    return (f"  {item['rule']} {name}: {item['value']:g} (max {item['threshold']:g}) "
            f"{item['evidence'][:200]} -> {item['remediation']}")


def _governance(root: Path, command: dict[str, Any]) -> list[str]:
    if not command["output_ref"]:
        return [f"  {command['reason']}"]
    data = json.loads(safe_path(root, command["output_ref"]).read_text("utf-8"))
    rows = [_finding(f) for f in data["code"]["findings"]
            if f["severity"] == "error" and f["status"] in ("new", "worse")]
    rows += [f"  commit {c['commit']}: {c['message']}" for c in data["commits"]
             if c["severity"] == "error"]
    rows += [f"  {p}" for p in data["problems"]]
    return _limited(rows or [f"  {command['reason'] or 'a check could not run: nvc lint'}"])


def _warnings(root: Path, commands: list[dict[str, Any]]) -> list[str]:
    """Named, not counted: a bare number makes the reader run more commands to find out."""
    reference = next((c["output_ref"] for c in commands if c["gate"] == GOVERNANCE), None)
    if not reference:
        return []
    data = json.loads(safe_path(root, reference).read_text("utf-8"))
    return _limited(["warning: " + _finding(f).strip() for f in data["code"]["findings"]
                     if f["severity"] == "warning" and f["status"] in ("new", "worse")
                     and f["rule"] != "map-outdated"])  # nothing to do about it now


def _command(root: Path, command: dict[str, Any]) -> list[str]:
    line = f"{command['gate']}: {command['status']}"
    if command["gate"] == GOVERNANCE:
        return [line, *_governance(root, command)]
    lines = [line + (f", {command['reason']}" if command["reason"] else "")]
    if command["output_ref"]:
        lines += [f"  full log: {command['output_ref']}", *_tail(root, command["output_ref"])]
    return lines


def _missing_gates(commands: list[dict[str, Any]]) -> list[str]:
    missing = [c["domain"] for c in commands if c["status"] == "blocked"
               and not c["argv"]]
    if not missing:
        return []
    others = " and ".join(m for m in missing if m != "testing")
    todo = ["run the project's own tests"] * ("testing" in missing)
    todo += [f"check {others} yourself"] * bool(others)
    return [f"  {' and '.join(todo)}, then report what you saw. The status stays blocked until a "
            f"person adds a gate to {HOME}/config.json; do not add one yourself."]


def swept_up(root: Path, task: dict[str, Any]) -> list[str]:
    """Files that were unfinished before the task and are now in one of its commits."""
    base = task.get("base_revision")
    if not base or not task.get("unfinished"):
        return []
    out = gitinfo.git(root, "diff", "--name-only", "-z", "--relative", base, "HEAD", "--") or ""
    return sorted(set(out.split("\0")) & set(task["unfinished"]))


def render_brief(root: Path, result: dict[str, Any], task: dict[str, Any], refreshed: bool) -> str:
    commands = result["commands"]
    passed = ", ".join(c["gate"] for c in commands if c["status"] == "passed")
    lines = [f"{result['gate_status'].upper()} {result['mode']}"
             + (f"; passed: {passed}" if passed else "")]
    for command in commands:
        lines += _command(root, command) if command["status"] != "passed" else []
    lines += _missing_gates(commands)
    lines += [f"accept {a['status']}: {a['text']}" for a in result["acceptance_checks"]
              if a["status"] != "passed"]
    lines += [f"blocked: {b}" for b in result["blockers"]]
    lines += _warnings(root, commands) + [f"risk: {r}" for r in result["risks"]]
    if files := swept_up(root, task):
        lines.append(f"risk: committed, but unfinished before this task: {', '.join(files)}")
    if refreshed:
        lines.append("map refreshed: the commit hook includes it" if hooks.installed(root) else
                     f"map refreshed: put {maps.GRAPH} in the same commit as the new files")
    return "\n".join(lines) + "\n"
