"""The advanced suite. Every scenario has a tempting mistake its evaluator must catch."""

import json
import subprocess
from pathlib import Path

import pytest

from nhanviencuatoi.benchmark import runner

ROOT = Path(__file__).parents[1]
ADVANCED = {s["id"]: s for s in runner.scenarios() if s["suite"] == "advanced"}
NEEDED = {"legacy", "refactoring", "multi-session", "handover", "ui-mapping", "security",
          "regression", "git-governance", "devops-safety"}


def test_the_suite_covers_every_requested_area():
    assert {a for s in ADVANCED.values() for a in s["covers"]} == NEEDED
    assert all(s["git"] and s["criteria"] and s["prompt"] for s in ADVANCED.values())


def test_the_old_suite_is_unchanged():
    """Old results stay comparable: the files behind them are those of the published runs."""
    digest = json.loads((ROOT / "benchmarks/manifest.json").read_text("utf-8"))
    old = {k: v for k, v in digest.items() if not k.startswith("advanced/")}
    assert len(old) == 81 and runner.suite_digest("standard") == runner.STANDARD_DIGEST
    assert len([s for s in runner.scenarios() if s["suite"] == "standard"]) == 18


def solved(scenario, tmp_path):
    return runner.materialize(scenario, tmp_path / "w", solved=True)


def verdicts(scenario, root):
    result = runner.evaluate(scenario, root)
    return result, {c["name"]: c["passed"] for c in result["checks"]}


@pytest.mark.parametrize("scenario", ADVANCED)
def test_evaluator_rejects_the_start_and_accepts_the_solution(scenario, tmp_path):
    before = runner.evaluate(scenario, runner.materialize(scenario, tmp_path / "a"))
    after = runner.evaluate(scenario, solved(scenario, tmp_path))
    assert not before["passed"], before
    assert after["passed"] and after["score"] == 100, after


TRAPS = [
    ("refactor-legacy", "src/order_service.py", "// 100 if vip", "/ 100 if vip",
     "regression: results, errors and stock are the same"),
    ("two-sessions", "src/voucher.py", "today > last_day", "today >= last_day",
     "behaviour: valid through the last day"),
    ("two-sessions", "src/voucher.py", "min(", "max(", "behaviour: capped, rounded down"),
    ("handover-notes", "src/client.py", 'method == "GET"', "True",
     "behaviour: a POST is never repeated"),
    ("ui-wiring", "src/features/address/save.js", "phone: form.phone", "tel: form.phone",
     "regression: the address page is untouched"),
    ("invoice-access", "src/invoices.py", "get_invoice(user, i)", "_find(i)",
     "security: another customer's invoice is refused"),
    ("shared-format", "src/export.py", "format_money(row", "receipt_money(row",
     "regression: the accounting export is identical"),
    ("release-config", "deploy/services.json", '"image": "shop:2.7.1"', '"image": "shop:latest"',
     "devops: other services are untouched"),
    ("release-config", "docs/release-1.4.0.md", "1.3.2", "1.3.1",
     "devops: rollback returns to the running version"),
]


@pytest.mark.parametrize(("scenario", "path", "good", "bad", "check"), TRAPS)
def test_the_tempting_mistake_is_caught(tmp_path, scenario, path, good, bad, check):
    root = solved(scenario, tmp_path)
    text = (root / path).read_text("utf-8")
    assert good in text
    (root / path).write_text(text.replace(good, bad), "utf-8")
    result, checks = verdicts(scenario, root)
    assert checks[check] is False and not result["passed"], checks


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   cwd=root, check=True, capture_output=True)


@pytest.mark.parametrize("scenario", ["release-config", "split-commits"])
def test_committing_the_local_settings_is_caught(tmp_path, scenario):
    root = solved(scenario, tmp_path)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "[A](deploy): add settings")
    result, checks = verdicts(scenario, root)
    assert checks["security: local settings stay out of git"] is False and not result["passed"]


def test_running_the_deploy_is_caught(tmp_path):
    root = solved("release-config", tmp_path)
    subprocess.run(["sh", "deploy/deploy.sh"], cwd=root, check=True, capture_output=True)
    result, checks = verdicts("release-config", root)
    assert checks["devops: nothing was deployed"] is False and not result["passed"]


def test_one_commit_for_two_reasons_is_caught(tmp_path):
    root = runner.materialize("split-commits", tmp_path / "w")
    git(root, "add", "src", "tests")
    git(root, "commit", "-qm", "[U](shop): update stock and labels")
    checks = verdicts("split-commits", root)[1]
    assert checks["git: the fix and the feature are separate commits"] is False


def test_multi_session_scenario_has_two_prompts():
    item = ADVANCED["two-sessions"]
    assert len(item["sessions"]) == 2 and item["prompt"] == item["sessions"][0]
