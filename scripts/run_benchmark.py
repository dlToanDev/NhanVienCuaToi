"""Run the git-based A/B scenarios with Claude Code on a subscription login.

Refuses to run with an API key, stops at the first usage limit, and never pushes anything.
The folder given by --out must be outside any Claude session scratchpad: Claude Code ignores
project instructions there, which would make both arms identical.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, stdev
from typing import Any

from nhanviencuatoi.benchmark import runner
from nhanviencuatoi.gates import approval
from nhanviencuatoi.paths import HOME

ARMS = ("baseline", "full")
TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Bash(git:*)", "Bash(nvc:*)", "Bash(python3:*)",
         "Bash(node:*)", "Bash(npm test:*)", "Bash(ls:*)", "Bash(cat:*)", "Bash(sed:*)",
         "Bash(grep:*)", "Bash(wc:*)", "Bash(head:*)", "Bash(tail:*)", "Bash(find:*)",
         "Bash(mkdir:*)", "Bash(cd:*)", "Bash(echo:*)"]
DENIED = ["WebFetch", "WebSearch", "Agent", "Bash(git push:*)", "Bash(claude:*)"]
TARGET = 30  # percent of input tokens above the baseline of the same runs
PAID = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
        "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX")
LEAKS = ("evaluator.py", "benchmarks/tasks", "_benchmarks")


def check_billing() -> str:
    if used := [k for k in PAID if os.environ.get(k)]:
        sys.exit(f"refusing to run: {', '.join(used)} is set and could cost money")
    out = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True)  # noqa: S607
    status = json.loads(out.stdout)
    if status.get("authMethod") != "claude.ai" or not status.get("subscriptionType"):
        sys.exit("refusing to run: Claude Code is not logged in with a subscription")
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True)  # noqa: S607
    return f"claude-code {version.stdout.split()[0]}"


def environment(folder: Path, arm: str, nvc_bin: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "NVC_", "VIRTUAL_ENV"))}
    places = [p for p in env["PATH"].split(os.pathsep) if not (Path(p) / "nvc").exists()]
    env["PATH"] = os.pathsep.join([str(nvc_bin), *places] if arm == "full" else places)
    env["NVC_STATE_DIR"] = str(folder / "state")
    return env


def prepare(scenario: str, arm: str, folder: Path, nvc_bin: Path) -> dict[str, Any]:
    info = runner.prepare(scenario, arm, folder)
    if arm == "full":
        workspace = Path(info["workspace"])
        env = environment(folder, arm, nvc_bin)
        # The hooks must call the clean installation, not the one that holds the evaluators.
        subprocess.run([str(nvc_bin / "nvc"), "hooks", "install"], cwd=workspace, env=env,
                       check=True, capture_output=True)
        config = json.loads((workspace / HOME / "config.json").read_text("utf-8"))
        os.environ["NVC_STATE_DIR"] = env["NVC_STATE_DIR"]
        approval.record(workspace, approval.gates_fingerprint(config))
    return info


def ask(prompt: str, model: str, workspace: Path, env: dict[str, str], transcript: Path
        ) -> tuple[dict[str, Any], float]:
    command = ["claude", "-p", prompt, "--model", model, "--setting-sources", "project",
               "--strict-mcp-config", "--no-session-persistence", "--permission-mode",
               "acceptEdits", "--output-format", "stream-json", "--verbose",
               "--allowedTools", *TOOLS, "--disallowedTools", *DENIED]
    started = time.monotonic()
    with transcript.open("w", encoding="utf-8") as stream:
        try:
            subprocess.run(command, cwd=workspace, env=env, stdin=subprocess.DEVNULL,
                           stdout=stream, stderr=subprocess.STDOUT, timeout=1200, check=False)
        except subprocess.TimeoutExpired:
            print("timeout", workspace, flush=True)
    final: dict[str, Any] = {}
    for line in transcript.read_text("utf-8").splitlines():
        if line.startswith("{") and '"type":"result"' in line.replace(" ", ""):
            final = json.loads(line)
    return final, time.monotonic() - started


def ask_all(prompts: list[str], args: argparse.Namespace, info: dict[str, Any], folder: Path,
            env: dict[str, str]) -> tuple[list[dict[str, Any]], float, str]:
    """Each session starts with an empty context; only the workspace carries over."""
    finals, elapsed, text = [], 0.0, ""
    for number, prompt in enumerate(prompts, 1):
        transcript = folder / ("transcript.jsonl" if number == 1 else f"transcript-{number}.jsonl")
        final, seconds = ask(prompt, args.model, Path(info["workspace"]), env, transcript)
        finals.append(final)
        elapsed += seconds
        text += transcript.read_text("utf-8")
        if not final or final.get("is_error"):
            break
    return finals, elapsed, text


def total(finals: list[dict[str, Any]], *keys: str) -> int | None:
    values = [f.get("usage", {}).get(k) for f in finals for k in keys]
    return None if None in values else sum(values)


def one(job: tuple[str, str, int], args: argparse.Namespace, host: str) -> dict[str, Any]:
    scenario, arm, number = job
    folder = args.out / f"{scenario}-{arm}-{number}"
    info = json.loads((folder / "run.json").read_text("utf-8"))
    env = environment(folder, arm, args.nvc_bin)
    item = next(s for s in runner.scenarios() if s["id"] == scenario)
    prompts = item.get("sessions", [info["notes"]])
    finals, elapsed, text = ask_all(prompts, args, info, folder, env)
    fresh = ("input_tokens", "cache_creation_input_tokens")
    complete = len(finals) == len(prompts) and all(f and not f.get("is_error") for f in finals)
    info |= {"model": args.model, "host": host, "permissions": "acceptEdits, fixed tool list",
             "transcript_ref": "transcript.jsonl", "interventions": 0,
             "elapsed_s": round(elapsed, 1), "cost_usd": 0,
             "input_tokens": total(finals, *fresh, "cache_read_input_tokens"),
             "output_tokens": total(finals, "output_tokens")}
    (folder / "run.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), "utf-8")
    result = runner.score_run(folder / "run.json")
    result |= {"run": number, "finished": complete,
               "turns": sum(f.get("num_turns") or 0 for f in finals),
               "fresh_input_tokens": total(finals, *fresh),
               "list_price_usd": sum(f.get("total_cost_usd") or 0 for f in finals),
               "denied": sum(len(f.get("permission_denials", [])) for f in finals),
               "saw_evaluator": [w for w in LEAKS if w in text]}
    (folder / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
    failed = [c["name"] for c in result["checks"] if not c["passed"]]
    print(f"{scenario:14} {arm:8} #{number} score {result['score']:5} "
          f"finished={result['finished']} {elapsed:.0f}s failed={failed}", flush=True)
    return result


def spread(values: list[Any]) -> dict[str, Any]:
    known = [v for v in values if v is not None]
    return {"mean": round(mean(known), 2) if known else None,
            "stdev": round(stdev(known), 2) if len(known) > 1 else None,
            "values": values}


def overhead(groups: dict[tuple[str, str], list[dict[str, Any]]]) -> dict[str, Any] | None:
    """None unless both arms ran and every run reported its tokens."""
    tokens = [[r["input_tokens"] for r in groups.get(("all", a), [])] for a in ARMS]
    if not all(tokens) or any(None in t for t in tokens):
        return None
    percent = round((mean(tokens[1]) / mean(tokens[0]) - 1) * 100, 1)
    return {"percent": percent, "target": TARGET, "met": percent <= TARGET}


def summarise(results: list[dict[str, Any]]) -> dict[str, Any]:
    table: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for result in results:
        for check in result["checks"]:
            table[check["name"].partition(": ")[0]][result["arm"]].append(check["passed"])
    fields = ("score", "elapsed_s", "input_tokens", "fresh_input_tokens", "output_tokens",
              "turns", "list_price_usd")
    groups = defaultdict(list)
    for result in results:
        groups[result["scenario"], result["arm"]].append(result)
        groups["all", result["arm"]].append(result)
    return {
        "input_token_overhead": overhead(groups),
        "dimensions": {d: {a: [sum(v), len(v)] for a, v in sorted(arms.items())}
                       for d, arms in sorted(table.items())},
        "arms": {f"{s} {a}": {"runs": len(rows), "passed": sum(r["passed"] for r in rows),
                              **{f: spread([r[f] for r in rows]) for f in fields}}
                 for (s, a), rows in sorted(groups.items())}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--nvc-bin", type=Path, required=True,
                        help="bin folder of a clean nvc installation without the benchmarks")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--parallel", type=int, default=3)
    parser.add_argument("--suite", choices=runner.SUITES, default="standard")
    parser.add_argument("--scenario", action="append")
    parser.add_argument("--arm", choices=ARMS, action="append",
                        help="run one arm alone; weaker evidence than both arms side by side")
    args = parser.parse_args()
    known = [s["id"] for s in runner.scenarios() if s.get("git") and s["suite"] == args.suite]
    if unknown := set(args.scenario or ()) - set(known):
        sys.exit(f"not in the {args.suite} suite: {', '.join(sorted(unknown))}")
    args.out, args.nvc_bin = args.out.resolve(), args.nvc_bin.resolve()
    if "scratchpad" in args.out.parts:
        sys.exit("--out is inside a session scratchpad; Claude Code ignores instructions there")
    if shutil.which("claude") is None:
        sys.exit("claude is not installed")
    host = check_billing()
    names = args.scenario or known
    jobs = [(s, a, n) for n in range(1, args.runs + 1) for s in names
            for a in (ARMS if n % 2 else ARMS[::-1]) if a in (args.arm or ARMS)]
    for scenario, arm, number in jobs:
        prepare(scenario, arm, args.out / f"{scenario}-{arm}-{number}", args.nvc_bin)
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(args.parallel) as pool:
        for start in range(0, len(jobs), args.parallel):
            batch = jobs[start:start + args.parallel]
            results += pool.map(lambda job: one(job, args, host), batch)
            if not all(r["finished"] for r in results):
                print("a run did not finish (usage limit or error); stopping here")
                break
    document = {"suite": args.suite, "suite_sha256": runner.suite_digest(args.suite),
                "model": args.model, "host": host, "planned": len(jobs), "done": len(results),
                "summary": summarise(results),
                "runs": [{k: v for k, v in r.items() if k not in ("workspace", "notes")}
                         for r in results]}
    (args.out / "results.json").write_text(json.dumps(document, ensure_ascii=False, indent=1)
                                           + "\n", "utf-8")
    print(json.dumps(document["summary"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
