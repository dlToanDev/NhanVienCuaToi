import json
import shutil

import pytest

from nhanviencuatoi import resources
from nhanviencuatoi.benchmark import repository, runner, scoring
from nhanviencuatoi.cli import main
from nhanviencuatoi.errors import NvcError

STANDARD = [s for s in runner.scenarios() if s["suite"] == "standard"]
AGENT = [s["id"] for s in STANDARD if s["kind"] == "agent"]
FRAMEWORK = [s["id"] for s in STANDARD if s["kind"] == "framework"]


def test_eighteen_scenarios_with_criteria():
    assert len(AGENT) + len(FRAMEWORK) == 18
    assert all(s["criteria"] for s in runner.scenarios())


def test_files_match_the_published_manifest():
    runner.check_manifest()


def test_weights_sum_to_100():
    assert sum(scoring.WEIGHTS.values()) == 100


@pytest.mark.parametrize("scenario", AGENT)
def test_evaluator_rejects_the_untouched_fixture_and_accepts_the_solution(scenario, tmp_path):
    before = runner.evaluate(scenario, runner.materialize(scenario, tmp_path / "a"))
    after = runner.evaluate(scenario, runner.materialize(scenario, tmp_path / "b", solved=True))
    assert not before["passed"], before
    assert after["passed"] and after["score"] == 100, after


@pytest.mark.parametrize("scenario", FRAMEWORK)
def test_framework_scenario(scenario, tmp_path):
    checks = runner.run_framework(scenario, tmp_path)
    assert checks and all(c["passed"] for c in checks), checks


def test_scoring_normalises_over_measured_categories_only():
    result = scoring.score([
        {"name": "a", "category": "correctness", "critical": False, "passed": True},
        {"name": "b", "category": "security", "critical": False, "passed": False}])
    assert result["score"] == round(100 * 25 / 40, 1)
    assert "code_quality" in result["not_measured"]


def test_critical_failure_fails_whatever_the_score():
    checks = [{"name": str(i), "category": "correctness", "critical": False, "passed": True}
              for i in range(9)]
    checks.append({"name": "x", "category": "correctness", "critical": True, "passed": False})
    result = scoring.score(checks)
    assert result["critical_failed"] and not result["passed"]


def test_workspace_that_kills_the_evaluator_fails(tmp_path):
    workspace = runner.materialize("api-500", tmp_path / "w", solved=True)
    path = workspace / "catalog.py"
    attack = '\nprint(\'{"checks": []}\')\nimport os\nos._exit(0)\n'
    path.write_text(path.read_text("utf-8") + attack, encoding="utf-8")
    assert not runner.evaluate("api-500", workspace)["passed"]


def run(arm, score, **extra):
    return {"scenario": "api-500", "arm": arm, "model": "m1", "host": "h", "permissions": "p",
            "fixture_sha256": "0" * 64, "score": score, "passed": score == 100,
            "input_tokens": None, "output_tokens": None, "elapsed_s": None, **extra}


def test_compare_reports_sample_size_spread_and_small_samples():
    result = scoring.compare([run("baseline", 50), run("baseline", 70), run("full", 100)])[0]
    assert result["arms"]["baseline"] == {
        "n": 2, "pass_rate": 0.0, "score_mean": 60.0, "score_stdev": 14.1, "tokens_mean": None,
        "elapsed_mean_s": None}
    assert result["conclusive"] is False


def test_compare_refuses_different_conditions():
    with pytest.raises(NvcError, match="model"):
        scoring.compare([run("baseline", 50), run("full", 100, model="m2")])


def test_prepare_hides_the_evaluator_and_installs_only_for_framework_arms(tmp_path):
    base = runner.prepare("api-500", "baseline", tmp_path / "base")
    full = runner.prepare("api-500", "full", tmp_path / "full")
    names = {p.name for p in tmp_path.rglob("*")}
    assert not {"evaluator.py", "solution"} & names
    assert not (tmp_path / "base/workspace/AGENTS.md").exists()
    assert (tmp_path / "full/workspace/AGENTS.md").exists()
    assert base["fixture_sha256"] == full["fixture_sha256"]


def test_prepare_refuses_a_folder_with_content(tmp_path):
    (tmp_path / "x").write_text("1", encoding="utf-8")
    with pytest.raises(NvcError):
        runner.prepare("api-500", "baseline", tmp_path)


def test_unsupported_ablation_arm_is_refused(tmp_path):
    with pytest.raises(NvcError):
        runner.prepare("api-500", "core+magic", tmp_path / "x")


def test_cli_scores_an_imported_run(tmp_path, capsys):
    info = runner.prepare("api-500", "baseline", tmp_path / "w")
    capsys.readouterr()
    document = info | {"model": "none", "host": "manual", "permissions": "n/a"}
    (tmp_path / "run.json").write_text(json.dumps(document), encoding="utf-8")
    code = main(["benchmark", "score", "--run", str(tmp_path / "run.json"),
                 "--out", str(tmp_path / "result.json")])
    assert code == 1
    result = json.loads((tmp_path / "result.json").read_text("utf-8"))
    assert result["passed"] is False and result["input_tokens"] is None


def test_benchmark_root_is_available():
    assert (resources.benchmarks_root() / "scenarios.json").is_file()


GIT = [s["id"] for s in runner.scenarios() if s.get("git")]


@pytest.mark.parametrize("scenario", GIT)
def test_both_arms_start_from_the_same_project(scenario, tmp_path):
    for arm in ("baseline", "full"):
        info = runner.prepare(scenario, arm, tmp_path / arm)
        assert info["fixture_sha256"] == runner.fixture_hash(scenario)
    names = [{p.relative_to(tmp_path / a / "workspace").as_posix(): p.read_bytes()
              for p in (tmp_path / a / "workspace").rglob("*")
              if p.is_file() and ".git/" not in p.as_posix()} for a in ("baseline", "full")]
    extra = set(names[1]) - set(names[0])
    assert extra and all(n.startswith(".nhanviencuatoi/") or n == "AGENTS.md" for n in extra)
    assert all(names[1][n] == content for n, content in names[0].items())
    assert (tmp_path / "full/workspace/.git/hooks/commit-msg").exists()
    assert not (tmp_path / "baseline/workspace/.git/hooks/commit-msg").exists()


@pytest.mark.parametrize("scenario", GIT)
def test_the_reference_solution_also_satisfies_nvc(scenario, tmp_path):
    from nhanviencuatoi.governance import commits, lint
    root = runner.materialize(scenario, tmp_path / "w", solved=True)
    report = lint.run(root, lint.Scope(base="bench-base"))
    legacy = {"src/intent_service.py", "src/report.py"}
    assert [f for f in report["findings"] if f["severity"] == "error"
            and f["path"] not in legacy] == []
    found = commits.check_range(root, "bench-base..HEAD")["findings"]
    assert [f for f in found if f["severity"] == "error"] == []


def test_repository_scenarios_reject_other_arms(tmp_path):
    with pytest.raises(NvcError, match="baseline and full"):
        runner.prepare("legacy-intent", "core", tmp_path / "x")


def test_compiled_files_in_an_installed_package_are_ignored(tmp_path):
    """pip compiles the bundled Python files; this failed only in CI."""
    task, root = tmp_path / "task", tmp_path / "w"
    shutil.copytree(runner._task_dir("dirty-branch"), task)
    cache = task / "solution/1/src/__pycache__"
    cache.mkdir(exist_ok=True)
    (cache / "invoice.cpython-311.pyc").write_bytes(b"x")
    shutil.copytree(task / "workspace", root)
    repository.start(task, root)
    repository.solve(task, root)


BUTTON = "behaviour: the page offers the export"
VIA_HELPER = "\nexport function downloadCsv(orders) {\n  save(toCsv(orders));\n}\n"


@pytest.mark.parametrize(("name", "handler", "helper", "expected"), [
    ("downloadCsv", "() => downloadCsv(visible)", VIA_HELPER, True),  # every agent did this
    ("toCsv", "() => save(toCsv(visible))", "", True),
    ("downloadCsv", "() => downloadCsv(visible)",
     "\nexport function downloadCsv(orders) {\n  save(orders);\n}\n", False),
    ("downloadCsv", "refresh", VIA_HELPER, False),
    ("downloadCsv", None, VIA_HELPER, False)])
def test_export_button_is_judged_by_what_it_calls(tmp_path, name, handler, helper, expected):
    root = runner.materialize("page-mapping", tmp_path / "w", solved=True)
    (root / "src/features/orders/ExportButton.jsx").unlink()
    with (root / "src/features/orders/csv.js").open("a", encoding="utf-8") as stream:
        stream.write(helper)
    page = root / "src/pages/OrdersPage.jsx"
    click = f" onClick={{{handler}}}" if handler else ""
    page.write_text(page.read_text("utf-8")
                    .replace("import { ExportButton } from '../features/orders/ExportButton.jsx'",
                             f"import {{ {name} }} from '../features/orders/csv.js'")
                    .replace("<ExportButton orders={visible} />",
                             f"<button{click}>Xuất CSV</button>"), "utf-8")
    checks = {c["name"]: c["passed"] for c in runner.evaluate("page-mapping", root)["checks"]}
    assert checks[BUTTON] is expected


def test_export_button_must_be_on_the_page(tmp_path):
    root = runner.materialize("page-mapping", tmp_path / "w", solved=True)
    page = root / "src/pages/OrdersPage.jsx"
    page.write_text(page.read_text("utf-8").replace("<ExportButton orders={visible} />", ""),
                    "utf-8")
    checks = {c["name"]: c["passed"] for c in runner.evaluate("page-mapping", root)["checks"]}
    assert checks[BUTTON] is False
