"""The A/B script, driven with a stand-in for Claude Code. No model is called."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location("run_benchmark", ROOT / "scripts/run_benchmark.py")
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)
FAKE = """#!{python}
import json, sys
a = sys.argv[1:]
if a[:2] == ["auth", "status"]:
    print(json.dumps({{"authMethod": "claude.ai", "subscriptionType": "max"}}))
elif a == ["--version"]:
    print("0.0.0 (stand-in)")
else:
    with open("asked.txt", "a", encoding="utf-8") as f:
        f.write(a[1][:20] + "\\n")
    print(json.dumps({{"type": "result", "num_turns": 2, "is_error": False, "usage": {{
        "input_tokens": 1, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 100,
        "output_tokens": 5}}}}))
"""


@pytest.mark.skipif(os.name == "nt", reason="the stand-in is a script with a shebang")
def test_sessions_run_one_after_another_and_their_tokens_are_added(tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "claude").write_text(FAKE.format(python=sys.executable), encoding="utf-8")
    (tools / "claude").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC")}
    env["PATH"] = f"{tools}{os.pathsep}{env['PATH']}"
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/run_benchmark.py"), "--model", "none", "--runs", "1",
         "--out", str(tmp_path / "out"), "--nvc-bin", str(Path(sys.executable).parent),
         "--suite", "advanced", "--scenario", "two-sessions"],
        env=env, capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert done.returncode == 0, done.stderr
    result = json.loads((tmp_path / "out/results.json").read_text("utf-8"))
    assert result["suite"] == "advanced" and len(result["suite_sha256"]) == 64
    for run in result["runs"]:
        assert (run["input_tokens"], run["output_tokens"], run["turns"]) == (222, 10, 4)
        folder = tmp_path / "out" / f"two-sessions-{run['arm']}-1"
        assert len((folder / "workspace/asked.txt").read_text("utf-8").splitlines()) == 2
        assert (folder / "transcript.jsonl").is_file()
        assert (folder / "transcript-2.jsonl").is_file()
        assert run["passed"] is False  # the stand-in did no work


@pytest.mark.skipif(os.name == "nt", reason="the stand-in is a script with a shebang")
def test_one_arm_can_run_alone(tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "claude").write_text(FAKE.format(python=sys.executable), encoding="utf-8")
    (tools / "claude").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC")}
    env["PATH"] = f"{tools}{os.pathsep}{env['PATH']}"
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/run_benchmark.py"), "--model", "none", "--runs", "2",
         "--out", str(tmp_path / "out"), "--nvc-bin", str(Path(sys.executable).parent),
         "--scenario", "dirty-branch", "--arm", "full"],
        env=env, capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert done.returncode == 0, done.stderr
    result = json.loads((tmp_path / "out/results.json").read_text("utf-8"))
    assert [r["arm"] for r in result["runs"]] == ["full", "full"]


def test_scenarios_of_another_suite_are_refused(tmp_path):
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/run_benchmark.py"), "--model", "none", "--out",
         str(tmp_path / "out"), "--nvc-bin", ".", "--scenario", "two-sessions"],
        capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode != 0 and "standard" in done.stderr


def _row(arm, tokens):
    empty = dict.fromkeys(("score", "elapsed_s", "fresh_input_tokens", "output_tokens", "turns",
                           "list_price_usd"), 1)
    return {"scenario": "s", "arm": arm, "checks": [], "passed": True,
            "input_tokens": tokens, **empty}


@pytest.mark.parametrize(("full", "percent", "met"), [(130, 30.0, True), (131, 31.0, False)])
def test_the_token_target_is_relative_to_the_baseline_of_the_same_runs(full, percent, met):
    summary = script.summarise([_row("baseline", 100), _row("full", full)])
    assert summary["input_token_overhead"] == {"percent": percent, "target": 30, "met": met}


def test_no_overhead_is_claimed_without_both_arms_or_with_missing_numbers():
    for rows in ([_row("full", 100)], [_row("baseline", None), _row("full", 100)],
                 [_row("baseline", 100), _row("full", None), _row("full", 90)]):
        assert script.summarise(rows)["input_token_overhead"] is None
