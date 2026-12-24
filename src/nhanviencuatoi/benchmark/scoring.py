"""Published weights, normalisation and comparison."""

from collections import defaultdict
from collections.abc import Sequence
from statistics import mean, stdev
from typing import Any

from ..errors import NvcError

WEIGHTS = {"correctness": 25, "code_quality": 15, "verification": 15, "security": 15,
           "regression": 10, "maintainability": 5, "performance": 5, "resource_efficiency": 5,
           "reporting": 5}
MIN_RUNS = 3
CONDITIONS = ("model", "host", "permissions", "fixture_sha256")


def score(checks: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Each category earns its weight times its pass rate, scaled to the measured categories."""
    groups: dict[str, list[bool]] = defaultdict(list)
    for check in checks:
        groups[check["category"]].append(check["passed"])
    available = sum(WEIGHTS[c] for c in groups)
    earned = sum(WEIGHTS[c] * sum(v) / len(v) for c, v in groups.items())
    critical = any(c["critical"] and not c["passed"] for c in checks)
    return {"score": round(100 * earned / available, 1) if available else 0.0,
            "critical_failed": critical,
            "passed": bool(checks) and all(c["passed"] for c in checks),
            "measured": sorted(groups), "not_measured": sorted(set(WEIGHTS) - set(groups))}


def _mean(values: Sequence[Any]) -> float | None:
    """None unless every run reported the value: partial data would mislead."""
    return round(mean(values), 1) if values and None not in values else None


def compare(results: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    by_scenario: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for result in results:
        by_scenario[result["scenario"]].append(result)
    rows = []
    for scenario, runs in sorted(by_scenario.items()):
        for key in CONDITIONS:
            values = sorted({str(r[key]) for r in runs})
            if len(values) > 1:
                raise NvcError(f"{scenario}: runs differ in {key} ({', '.join(values)}); "
                               "they cannot be compared")
        arms: dict[str, Any] = {}
        for arm in sorted({r["arm"] for r in runs}):
            group = [r for r in runs if r["arm"] == arm]
            scores = [r["score"] for r in group]
            tokens = [None if None in (r["input_tokens"], r["output_tokens"])
                      else r["input_tokens"] + r["output_tokens"] for r in group]
            arms[arm] = {"n": len(group),
                         "pass_rate": round(mean(r["passed"] for r in group), 2),
                         "score_mean": round(mean(scores), 1),
                         "score_stdev": round(stdev(scores), 1) if len(scores) > 1 else None,
                         "tokens_mean": _mean(tokens),
                         "elapsed_mean_s": _mean([r["elapsed_s"] for r in group])}
        enough = len(arms) > 1 and all(a["n"] >= MIN_RUNS for a in arms.values())
        rows.append({"scenario": scenario, "arms": arms, "conclusive": enough,
                     "note": "descriptive only, no significance test" if enough else
                     f"needs at least two arms with {MIN_RUNS} runs each"})
    return rows
