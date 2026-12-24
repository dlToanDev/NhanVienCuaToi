"""Command line for governance."""

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import router, schema
from ..errors import BLOCKED, FAILED, OK, NvcError
from ..installer import BASELINE
from ..paths import project_root
from ..resources import pack_root
from . import baseline, hooks
from .branches import check_branch, current_branch, suggest_branch
from .commits import check_message, check_range
from .lint import Report, Scope, run

Args = argparse.Namespace
Command = Callable[..., argparse.ArgumentParser]
NO_ACTION = {"map-outdated"}  # locations are checked again when used; nvc lint still shows it
CODES = {"passed": OK, "failed": FAILED, "blocked": BLOCKED}


def _number(value: float | None) -> str:
    return "-" if value is None else f"{value:g}"


def _summary(report: Report) -> str:
    counts = ", ".join(f"{n} {k}" for k, n in report["summary"].items()) or "no findings"
    return f"{report['status'].upper()}: {report['scope']['files']} files, {counts}"


def _print_passing(report: Report) -> None:
    """For hooks: name new warnings, since a bare count makes agents go and look them up."""
    for item in report["findings"]:
        if item["status"] in ("new", "worse") and item["rule"] not in NO_ACTION:
            print(f"warning {item['rule']} {item['path']}: {item['evidence']}\n"
                  f"        -> {item['remediation']}")
    print(f"PASSED: {report['scope']['files']} files")


def print_report(report: Report, everything: bool = False) -> None:
    for item in report["findings"]:
        quiet = item["status"] in ("baseline", "excepted") or item["severity"] == "warning"
        if quiet and not everything and item["status"] == "baseline":
            continue
        name = item["path"] + (f" ({item['symbol']})" if item["symbol"] else "")
        old = f", was {_number(item['baseline'])}" if item["baseline"] is not None else ""
        print(f"{item['severity']:7} {item['status']:8} {item['rule']} {name}: "
              f"{_number(item['value'])} (max {_number(item['threshold'])}{old}) "
              f"{item['evidence']}")
        if item["status"] in ("new", "worse"):
            print(f"        -> {item['remediation']}")
    missing: dict[str, list[str]] = {}
    for check in report["checks"]:
        if check["status"] not in ("PASS", "FAIL"):
            missing.setdefault(f"{check['status']} {check['language']}: {check['detail']}",
                               []).append(check["check"])
    for reason, checks in missing.items():
        print(f"{reason} [{', '.join(checks)}]")
    for item in report["excluded"]:
        print(f"excluded {item['pattern']} ({item['files']} files): {item['reason']}")
    print(_summary(report))


def cmd_lint(args: Args) -> int:
    report = run(project_root(args.project), Scope(args.all, args.staged, args.base))
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_report(report)
    return CODES[report["status"]]


def cmd_audit(args: Args) -> int:
    root = project_root(args.project)
    report = run(root, Scope(everything=True))
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return OK
    print_report(report, everything=True)
    for rule, number in Counter(f["rule"] for f in report["findings"]).most_common():
        print(f"  {number:5} {rule}")
    branch = current_branch(root)
    for problem in check_branch(root, branch) if branch else []:
        print(f"branch {branch}: {problem}")
    print("Audit only reports; nvc lint decides.")
    return OK


def cmd_baseline_create(args: Args) -> int:
    entries = baseline.create(project_root(args.project))
    print(f"{len(entries)} accepted violations -> {BASELINE}. Review and commit it.")
    return OK


def cmd_baseline_update(args: Args) -> int:
    before, after = baseline.update(project_root(args.project))
    print(f"{before} -> {after} accepted violations")
    return OK


def _print_commits(findings: list[dict[str, str]]) -> int:
    for item in findings:
        where = f"{item['commit']} {item['title']}: " if "commit" in item else ""
        print(f"{item['severity']:7} {item['rule']} {where}{item['message']}")
    return FAILED if any(i["severity"] == "error" for i in findings) else OK


def cmd_commit_check(args: Args) -> int:
    root = project_root(args.project)
    if args.range:
        result = check_range(root, args.range)
        code = _print_commits(result["findings"])
        print(f"{result['checked']} commits checked")
        return code
    text = args.message
    if args.file:
        try:
            text = Path(args.file).read_text("utf-8")
        except OSError as err:
            raise NvcError(f"cannot read {args.file}: {err}") from None
    code = _print_commits(check_message(text))
    print("ok" if code == OK else "rejected")
    return code


def cmd_branch_check(args: Args) -> int:
    root = project_root(args.project)
    name = args.name if args.name is not None else current_branch(root)
    if name is None:
        print("not on a branch; use --name")
        return BLOCKED
    problems = check_branch(root, name)
    for problem in problems:
        print(f"error   {name}: {problem}")
    if not problems:
        print(f"ok {name}")
    return FAILED if problems else OK


def cmd_branch_suggest(args: Args) -> int:
    root = project_root(args.project)
    task = (schema.load("task", Path(args.task_file)) if args.task_file
            else router.route(args.task))
    print(suggest_branch(root, task))
    return OK


def cmd_hooks_install(args: Args) -> int:
    root = project_root(args.project)
    done = [p for p, _ in hooks.plan(root)] if args.dry_run else hooks.install(root)
    for path in done:
        print(f"{'would create' if args.dry_run else 'created'} {path}")
    if not done:
        print("already installed")
    return OK


def cmd_hooks_uninstall(args: Args) -> int:
    for path in hooks.uninstall(project_root(args.project)):
        print(f"deleted {path}")
    return OK


def cmd_hooks_run(args: Args) -> int:
    hooks.anchor_git_environment()
    stdin = sys.stdin.read() if args.name == "pre-push" else ""
    arguments = [str(Path(a).resolve()) if args.name == "commit-msg" else a
                 for a in args.arguments if a != "--"]
    problems, report = hooks.run_hook(project_root(args.project), args.name, arguments, stdin)
    for problem in problems:
        print(f"error   {problem}")
    code = FAILED if problems else OK
    if report is not None:
        if report["status"] == "passed":
            _print_passing(report)
        else:
            print_report(report)
        code = code or CODES[report["status"]]
    return code


def cmd_ci_print(args: Args) -> int:
    if not re.fullmatch(r"[^\r\n]+", args.install):
        raise NvcError("--install must be one line")
    template = (pack_root() / "templates/governance-ci.yml").read_text("utf-8")
    print(template.replace("@INSTALL@", json.dumps(args.install)), end="")
    return OK


def _register_code(top: Any, command: Command, nested: Callable[[str, str], Any]) -> None:
    sub = command(top, "lint", cmd_lint, "check changed files: size, clean code, architecture")
    scope = sub.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true", help="every file, not only changed ones")
    scope.add_argument("--staged", action="store_true", help="exactly what would be committed")
    scope.add_argument("--base", metavar="REV", help="everything since this commit or branch")
    sub.add_argument("--json", action="store_true")
    sub = command(top, "audit", cmd_audit, "report the whole project; never fails")
    sub.add_argument("--json", action="store_true")
    group = nested("baseline", "accepted debt of an existing project")
    command(group, "create", cmd_baseline_create, "record today's violations once")
    command(group, "update", cmd_baseline_update, "remove resolved debt; never adds any")


def register(top: Any, command: Command, nested: Callable[[str, str], Any]) -> None:
    _register_code(top, command, nested)
    group = nested("commit", "commit message rules")
    sub = command(group, "check", cmd_commit_check, "check a message or a range of commits")
    choice = sub.add_mutually_exclusive_group(required=True)
    choice.add_argument("--message")
    choice.add_argument("--file")
    choice.add_argument("--range", metavar="BASE..HEAD")

    group = nested("branch", "branch names; never creates, merges or deletes")
    sub = command(group, "check", cmd_branch_check, "check the current branch or a name")
    sub.add_argument("--name")
    sub = command(group, "suggest", cmd_branch_suggest, "propose a name for a task")
    choice = sub.add_mutually_exclusive_group(required=True)
    choice.add_argument("--task")
    choice.add_argument("--task-file")

    group = nested("hooks", "git hooks, only when you ask for them")
    sub = command(group, "install", cmd_hooks_install, "add hooks; stops if any already exist")
    sub.add_argument("--dry-run", action="store_true")
    command(group, "uninstall", cmd_hooks_uninstall, "remove unchanged hooks of this tool")
    sub = command(group, "run", cmd_hooks_run, "what the hooks call")
    sub.add_argument("name", choices=hooks.NAMES)
    sub.add_argument("arguments", nargs=argparse.REMAINDER)

    group = nested("ci", "continuous integration")
    sub = command(group, "print", cmd_ci_print, "print a GitHub Actions quality gate")
    sub.add_argument("--install", required=True, help="command that installs nvc on the runner")
