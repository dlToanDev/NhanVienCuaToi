"""`nvc` command line."""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from . import __version__, gitinfo, installer, memory, router, schema, session
from .adapters import ADAPTERS
from .benchmark import commands as benchmark_commands
from .context import build_context, render_context
from .errors import BLOCKED, FAILED, OK, NvcError
from .feedback.report import prepare
from .gates import approval, brief, evidence, report
from .governance import baseline, hooks, lint
from .governance import commands as governance_commands
from .mapping import graph as maps
from .mapping.resolver import resolve
from .mapping.runtime import merge_runtime
from .mapping.scanner import rescan
from .paths import HOME, project_root, safe_path

Args = argparse.Namespace
Command = Callable[..., argparse.ArgumentParser]
STATUS_CODE = {"passed": OK, "resolved": OK, "failed": FAILED}


def _dump(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _write_json(root: Path, relative: str, value: Any) -> None:
    path = safe_path(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    installer.write_atomic(path, (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode())


def _config(root: Path) -> dict[str, Any]:
    path = safe_path(root, f"{HOME}/config.json")
    if not path.exists():
        raise NvcError("not installed here; run `nvc init --dry-run`")
    return schema.load("config", path)


def _run_plan(plan: installer.Plan, dry_run: bool) -> int:
    for action in plan.changes:
        print(f"{action.op:7} {action.path}")
    for action in plan.conflicts:
        print(f"CONFLICT {action.path}: {action.note}\n{action.diff}")
    for note in plan.notes:
        print(f"note    {note}")
    if not plan.changes and not plan.conflicts:
        print("Không có thay đổi.")
    if plan.conflicts and dry_run:
        return 4
    if dry_run:
        print("(dry-run: chưa ghi gì)")
        return OK
    installer.apply_plan(plan)
    return OK


def cmd_init(args: Args) -> int:
    root = project_root(args.project)
    plan = installer.plan_install(root, args.agent)
    if args.hooks:
        for path, _ in hooks.plan(root):  # raises before anything is written
            print(f"create  {path}")
    code = _run_plan(plan, args.dry_run)
    if args.dry_run or code != OK:
        return code
    if not (root / installer.BASELINE).exists():
        found = baseline.create(root)
        print(f"create  {installer.BASELINE}: {len(found)} existing violations accepted as debt")
    if args.hooks:
        hooks.install(root)
    elif not hooks.installed(root):
        print("Git hooks are not installed; add them with: nvc hooks install")
    return OK


def cmd_update(args: Args) -> int:
    manifest = installer.load_manifest(project_root(args.project))
    if manifest is None:
        raise NvcError("not installed here; run `nvc init`")
    plan = installer.plan_install(args.project, manifest["adapter"])
    if not plan.changes and not plan.conflicts:
        print("Không có thay đổi.")
        return OK
    return _run_plan(plan, args.dry_run)


def cmd_uninstall(args: Args) -> int:
    root = project_root(args.project)
    code = _run_plan(installer.plan_uninstall(root), args.dry_run)
    if left := hooks.installed(root):
        print(f"note    {len(left)} git hooks remain; remove them with: nvc hooks uninstall")
    return code


def cmd_doctor(args: Args) -> int:
    root = project_root(args.project)
    checks = installer.doctor(root)
    if (root / maps.GRAPH).exists():
        fresh = maps.check_map(root, maps.load_raw(root))["ok"]
        checks.append({"check": "map", "status": "ok" if fresh else "warning",
                       "detail": "fresh" if fresh else "stale; run nvc map scan"})
    for check in checks:
        print(f"{check['status']:8} {check['check']}: {check['detail']}")
    return FAILED if any(c["status"] == "failed" for c in checks) else OK


def _criteria(texts: Sequence[str]) -> list[dict[str, str]]:
    return [{"text": t, **({"gate": g} if g else {})}
            for t, _, g in (a.partition("::") for a in texts)]


def cmd_prepare(args: Args) -> int:
    root = project_root(args.project)
    print(session.prepare(root, args.request, args.path, _criteria(args.accept)), end="")
    return OK


def cmd_route(args: Args) -> int:
    root = project_root(args.project)
    if args.escalate:
        old = schema.load("task", Path(args.escalate))
        task = router.escalate(old, args.path)
        task["base_revision"] = old.get("base_revision")
    else:
        if not args.task:
            raise NvcError("--task or --escalate is required")
        task = router.route(args.task, args.path, _criteria(args.accept))
        task["base_revision"] = gitinfo.revision(root)
    schema.validate("task", task)
    if args.out:
        _write_json(root, args.out, task)
        print(f"{task['mode']} {task['kind']} → {args.out}")
        for reason in task["reasons"]:
            print(f"  {reason}")
        if task["needs_resolution"]:
            print("  UI location is unclear: resolve it before editing")
        if task["approval_required"]:
            print("  a person must approve: nvc approve --task-file " + args.out)
    else:
        _dump(task)
    return OK


def cmd_context(args: Args) -> int:
    if args.show:
        print(session.show(project_root(args.project), args.show), end="")
        return OK
    if not args.task_file:
        raise NvcError("--task-file or --show is required")
    task = schema.load("task", Path(args.task_file))
    installed = project_root(args.project) / HOME / "pack"
    context = build_context(task, installed if installed.is_dir() else None)
    context["files"] = lint.room(project_root(args.project), task["relevant_paths"])
    if args.json:
        _dump(context)
    else:
        print(render_context(context), end="")
    return OK


def cmd_map_scan(args: Args) -> int:
    root = project_root(args.project)
    options = _config(root).get("scan", {})
    graph = rescan(root, options.get("include", ()), options.get("exclude", ()))
    maps.save_graph(root, graph)
    print(f"{len(graph['inputs'])} files, {len(graph['nodes'])} nodes, {len(graph['edges'])} edges,"
          f" {len(graph['unresolved'])} unresolved → {maps.GRAPH}")
    for item in graph["unresolved"][:10]:
        print(f"  unresolved {item['path']}:{item.get('line_hint', '?')} {item['reason']}")
    return OK


def cmd_map_check(args: Args) -> int:
    root = project_root(args.project)
    options = _config(root).get("scan", {})
    result = maps.check_map(root, maps.load_raw(root), options.get("include", ()),
                            options.get("exclude", ()))
    _dump(result)
    return OK if result["ok"] else FAILED


def cmd_map_trace(args: Args) -> int:
    graph = maps.load_graph(project_root(args.project))
    result = maps.trace(graph, args.id, args.depth, args.limit)
    if args.json:
        _dump(result)
        return OK
    for node in result["nodes"]:
        source = node.get("source", {})
        place = f"  {source['path']}" if source else ""
        print(f"{node['kind']:9} {node['id']}{place}{'  [STALE]' if node.get('stale') else ''}")
    for edge in result["edges"]:
        print(f"  {edge['from']} --{edge['type']}--> {edge['to']} ({edge['confidence']})")
    if result["truncated"]:
        print("(truncated; raise --limit)")
    return OK


def cmd_map_import(args: Args) -> int:
    root = project_root(args.project)
    document = schema.load("runtime", Path(args.file))
    graph = maps.load_raw(root)
    print(json.dumps(merge_runtime(graph, document)))
    maps.save_graph(root, graph)
    return OK


def cmd_feedback_resolve(args: Args) -> int:
    root = project_root(args.project)
    feedback = prepare(schema.load("feedback", Path(args.file)),
                       _config(root).get("origin_allowlist", []))
    result = resolve(maps.load_graph(root), feedback)
    if args.save:
        feedback["candidate_resolution"] = result
        schema.validate("feedback", feedback)
        _write_json(root, f"{HOME}/feedback/{feedback['id']}.json", feedback)
    if args.json:
        _dump(result)
    else:
        print(result["status"])
        for candidate in result["candidates"]:
            source = candidate["source"] or {}
            print(f"  {candidate['score']:4} {candidate['id']} [{candidate['confidence']}] "
                  f"{source.get('path', 'chưa rõ mã nguồn')}")
            for reason in candidate["evidence"]:
                print(f"       - {reason}")
        if result["question"]:
            print(f"Hỏi: {result['question']}")
    return STATUS_CODE.get(result["status"], BLOCKED)


def cmd_approve(args: Args) -> int:
    root = project_root(args.project)
    if args.governance:
        waiting = lint.pending(root, args.base)
        for _, text in waiting:
            print(text)
        if not waiting:
            print("nothing to approve")
            return OK
        fingerprints = [f for f, _ in waiting]
    elif args.task_file:
        task = schema.load("task", Path(args.task_file))
        print(f"{task['mode']} {', '.join(task['risk_flags'])}\n{task['request']}")
        for path in task["relevant_paths"]:
            print(f"  {path}")
        fingerprints = [approval.task_fingerprint(task)]
    else:
        config = _config(root)
        for gate in config["gates"]:
            print(json.dumps(gate, ensure_ascii=False))
        print("required domains: " + json.dumps(config.get("required_domains", {})))
        for domain, reason in config.get("not_applicable", {}).items():
            print(f"{domain}: not applicable, {reason}")
        fingerprints = [approval.gates_fingerprint(config)]
    print("fingerprint " + ",".join(fingerprints))
    if not sys.stdin.isatty():
        print("A person must approve this at a terminal.", file=sys.stderr)
        return BLOCKED
    if input("Type 'yes' to approve: ").strip() != "yes":
        print("not approved")
        return BLOCKED
    for fingerprint in fingerprints:
        approval.record(root, fingerprint)
    print("approved")
    return OK


def cmd_verify(args: Args) -> int:
    root = project_root(args.project)
    task = session.load_task(root, args.task_file)
    refreshed = brief.refresh_map(root, _config(root).get("scan", {}))
    result = evidence.verify(root, task, args.assume, args.before_after)
    if args.json:
        _dump(result)
    elif args.full:
        print(report.render_report(root), end="")
    else:
        print(brief.render_brief(root, result, task, refreshed), end="")
        if not args.task_file:
            _take_on_new_risks(root, task, result["files_changed"] or [])
    return STATUS_CODE.get(result["gate_status"], BLOCKED)


def _take_on_new_risks(root: Path, task: router.Task, files: list[str]) -> None:
    """This run stays blocked. The task grows, and its new rules are shown before the next run."""
    wider = session.widen(task, files)
    if (wider["mode"], wider["risk_flags"], wider["approval_required"]) != (
            task["mode"], task["risk_flags"], task["approval_required"]):
        session.save_task(root, wider)
        print(session.added(root, task, wider) + "Follow these, then run nvc verify again.")


def cmd_report(args: Args) -> int:
    root = project_root(args.project)
    print(report.render_report(root), end="")
    return STATUS_CODE.get(report.current_status(root), BLOCKED)


def cmd_memory_add(args: Args) -> int:
    added = memory.add(project_root(args.project), args.kind, args.text, args.source)
    print("added" if added else "already recorded")
    return OK


def cmd_memory_check(args: Args) -> int:
    found = memory.entries(project_root(args.project))
    for entry in found:
        print(f"{'STALE' if entry['stale'] else 'ok':5} {entry['kind']} {entry['text']} "
              f"({entry['source']})")
    return FAILED if any(e["stale"] for e in found) else OK


def _register_install(top: Any, command: Command) -> None:
    for name, run, text in (("init", cmd_init, "install into a project"),
                            ("update", cmd_update, "update the installed pack"),
                            ("uninstall", cmd_uninstall, "remove unmodified installed files")):
        sub = command(top, name, run, text)
        sub.add_argument("--dry-run", action="store_true", help="show the plan, write nothing")
        if name == "init":
            sub.add_argument("--agent", choices=sorted(ADAPTERS), default="codex")
            sub.add_argument("--hooks", action="store_true", help="also install the git hooks")
    command(top, "doctor", cmd_doctor, "check the installation")


def _register_task(top: Any, command: Command) -> None:
    sub = command(top, "prepare", cmd_prepare, "start, widen or resume a task: all it needs, once")
    sub.add_argument("request", nargs="?", help="the request; leave out to resume or widen")
    sub.add_argument("--path", action="append", default=[], help="file involved (repeatable)")
    sub.add_argument("--accept", action="append", default=[], metavar="TEXT[::GATE]",
                     help="acceptance criterion, optionally tied to a gate id")

    sub = command(top, "route", cmd_route, "choose mode, skills and evidence for a task")
    sub.add_argument("--task", help="the request, in Vietnamese or English")
    sub.add_argument("--escalate", metavar="FILE", help="re-route an existing task file")
    sub.add_argument("--path", action="append", default=[], help="file involved (repeatable)")
    sub.add_argument("--accept", action="append", default=[], metavar="TEXT[::GATE]",
                     help="acceptance criterion, optionally tied to a gate id")
    sub.add_argument("--out", help="write the task here, relative to the project")

    sub = command(top, "context", cmd_context, "print only the guidance this task needs")
    sub.add_argument("--task-file")
    sub.add_argument("--show", action="append", metavar="KIND/NAME",
                     help="print one guide in full, for example governance/size")
    sub.add_argument("--json", action="store_true")

    sub = command(top, "approve", cmd_approve, "human approval, at a terminal only")
    choice = sub.add_mutually_exclusive_group(required=True)
    choice.add_argument("--gates", action="store_true")
    choice.add_argument("--governance", action="store_true",
                        help="weaker rules, exceptions, raised debt and linter commands")
    choice.add_argument("--task-file")
    sub.add_argument("--base", metavar="REV", help="with --governance: compare with this commit")

    sub = command(top, "verify", cmd_verify, "run approved gates and write evidence")
    sub.add_argument("--task-file", help="default: the task of nvc prepare")
    sub.add_argument("--full", action="store_true", help="the whole report, in Vietnamese")
    sub.add_argument("--assume", action="append", default=[], help="assumption to record")
    sub.add_argument("--before-after", action="append", default=[], metavar="FILE")
    sub.add_argument("--json", action="store_true")
    command(top, "report", cmd_report, "summarise the latest evidence in Vietnamese")


def _register_knowledge(command: Command, nested: Callable[[str, str], Any]) -> None:
    group = nested("map", "project map")
    command(group, "scan", cmd_map_scan, "scan source files")
    command(group, "check", cmd_map_check, "find stale, missing or duplicate entries")
    sub = command(group, "trace", cmd_map_trace, "follow UI to API, database and tests")
    sub.add_argument("--id", required=True)
    sub.add_argument("--depth", type=int, default=6)
    sub.add_argument("--limit", type=int, default=40)
    sub.add_argument("--json", action="store_true")
    sub = command(group, "import", cmd_map_import, "merge a web-inspector capture")
    sub.add_argument("--file", required=True)

    group = nested("feedback", "user feedback")
    sub = command(group, "resolve", cmd_feedback_resolve, "match feedback to one element, or ask")
    sub.add_argument("--file", required=True)
    sub.add_argument("--save", action="store_true", help="store the redacted feedback locally")
    sub.add_argument("--json", action="store_true")

    group = nested("memory", "verified lessons and decisions")
    sub = command(group, "add", cmd_memory_add, "record one entry with its source")
    sub.add_argument("--kind", choices=("lesson", "decision"), required=True)
    sub.add_argument("--text", required=True)
    sub.add_argument("--source", required=True, help="file that proves it")
    command(group, "check", cmd_memory_check, "list entries, flag stale ones")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nvc", description="Engineering discipline for AI coding agents. Never calls a model.",
        epilog="exit codes: 0 ok, 1 failed, 2 bad input, 3 blocked/ambiguous/unverified, "
               "4 conflict")
    parser.add_argument("--version", action="version", version=f"nvc {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project", type=Path, default=Path("."), help="project root (default: .)")

    def command(group: Any, name: str, run: Callable[[Args], int], text: str
                ) -> argparse.ArgumentParser:
        sub: argparse.ArgumentParser = group.add_parser(name, help=text, description=text,
                                                        parents=[common])
        sub.set_defaults(run=run)
        return sub

    def nested(name: str, text: str) -> Any:
        return top.add_parser(name, help=text).add_subparsers(dest=f"{name}_command", required=True)

    top = parser.add_subparsers(dest="command", required=True)
    _register_install(top, command)
    _register_task(top, command)
    _register_knowledge(command, nested)
    governance_commands.register(top, command, nested)
    benchmark_commands.register(command, nested)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        return int(args.run(args))
    except NvcError as err:
        print(f"nvc: {err}", file=sys.stderr)
        return err.exit_code


if __name__ == "__main__":
    sys.exit(main())
