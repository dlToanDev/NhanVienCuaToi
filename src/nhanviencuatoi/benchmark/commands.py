"""Command line for the benchmark harness. It never starts an agent."""

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..errors import BLOCKED, FAILED, OK, NvcError
from ..installer import write_atomic
from . import runner, scoring

Args = argparse.Namespace


def cmd_bench_list(args: Args) -> int:
    for item in runner.scenarios():
        print(f"{item['suite']:8} {item['kind']:9} {item['id']:20} "
              f"{item['title']}: {item['criteria']}")
    return OK


def cmd_bench_selfcheck(args: Args) -> int:
    rows = runner.selfcheck()
    for row in rows:
        print(f"{'ok' if row['passed'] else 'FAILED':6} {row['kind']:9} {row['scenario']:20} "
              f"{row['detail']}")
    print("Evaluators and framework only. No agent was run.")
    return OK if all(r["passed"] for r in rows) else FAILED


def cmd_bench_prepare(args: Args) -> int:
    info = runner.prepare(args.scenario, args.arm, args.out)
    print(f"workspace {info['workspace']}\nprompt    {info['notes']}\n"
          f"record    {args.out / 'run.json'} (fill in model, host, permissions, tokens)")
    return OK


def cmd_bench_score(args: Args) -> int:
    result = runner.score_run(args.run_file)
    for check in result["checks"]:
        print(f"{'ok' if check['passed'] else 'FAILED':6} {check['category']:15} {check['name']}")
    print(f"score {result['score']}/100 over {', '.join(result['measured'])}; "
          f"not measured: {', '.join(result['not_measured'])}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(args.out, (json.dumps(result, indent=2, ensure_ascii=False)
                                + "\n").encode())
    return OK if result["passed"] else FAILED


def cmd_bench_compare(args: Args) -> int:
    try:
        results = [json.loads(p.read_text("utf-8")) for p in args.results]
        rows = scoring.compare(results)
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise NvcError(f"cannot read results: {err!r}") from None
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return OK if all(r["conclusive"] for r in rows) else BLOCKED


def register(command: Callable[..., argparse.ArgumentParser],
             nested: Callable[[str, str], Any]) -> None:
    group = nested("benchmark", "compare agent runs; never starts an agent")
    command(group, "list", cmd_bench_list, "list scenarios")
    command(group, "selfcheck", cmd_bench_selfcheck, "check evaluators and framework scenarios")
    sub = command(group, "prepare", cmd_bench_prepare, "create a clean workspace for one run")
    sub.add_argument("--scenario", required=True)
    sub.add_argument("--arm", choices=runner.ARMS, required=True)
    sub.add_argument("--out", type=Path, required=True)
    sub = command(group, "score", cmd_bench_score, "score a finished run with the hidden evaluator")
    sub.add_argument("--run", dest="run_file", type=Path, required=True)
    sub.add_argument("--out", type=Path)
    sub = command(group, "compare", cmd_bench_compare, "compare scored runs")
    sub.add_argument("results", nargs="+", type=Path)
