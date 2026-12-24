"""Run a project's own linter and read its JSON. Anything but a clean run is not a pass."""

import json
import os
import subprocess
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ..feedback.redaction import redact
from ..gates import approval
from ..gates.runner import find_program, safe_environment
from ..hashing import sha256
from .policy import Finding, Policy

Hit = tuple[str, str, int, str]  # file, rule, line, message


def fingerprint(linter: dict[str, Any]) -> str:
    return sha256(b"linter:" + json.dumps(linter, sort_keys=True).encode())


def approved(root: Path, digest: str) -> bool:
    """By a person on this machine, or listed by the owner of the CI settings."""
    listed = os.environ.get("NVC_APPROVED_GOVERNANCE", "").replace(",", " ").split()
    return digest in listed or approval.is_approved(root, digest)


def _ruff(data: Any) -> Iterator[Hit]:
    for item in data:
        yield item["filename"], item["code"] or "syntax", item["location"]["row"], item["message"]


def _eslint(data: Any) -> Iterator[Hit]:
    for file in data:
        for item in file["messages"]:
            yield (file["filePath"], item.get("ruleId") or "syntax", item.get("line", 1),
                   item["message"])


def _oxlint(data: Any) -> Iterator[Hit]:
    for item in data["diagnostics"]:
        spans = [label["span"]["line"] for label in item.get("labels", [])]
        yield item["filename"], item.get("code") or "syntax", min(spans, default=1), item["message"]


_FORMATS = {"ruff": _ruff, "eslint": _eslint, "oxlint": _oxlint}


def _relative(root: Path, name: str) -> str:
    path = (root / name).resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else name


def _group(root: Path, linter: dict[str, Any], output: str) -> list[Finding]:
    groups: dict[tuple[str, str], list[tuple[int, str]]] = defaultdict(list)
    for name, rule, line, message in _FORMATS[linter["format"]](json.loads(output)):
        groups[_relative(root, name), rule].append((line, message))
    return [Finding(f"{linter['id']}:{rule}", path, len(hits), 0,
                    redact("; ".join(f"line {n}: {m[:120]}" for n, m in sorted(hits)[:3]))[0])
            for (path, rule), hits in sorted(groups.items())]


def _run(root: Path, linter: dict[str, Any]) -> tuple[str, str, list[Finding]]:
    if not approved(root, fingerprint(linter)):
        return "BLOCKED", "a person must run nvc approve --governance", []
    env = safe_environment()
    program = find_program(linter["argv"][0], root, env)
    if program is None:
        return "NOT_RUN", f"command not found: {linter['argv'][0]}", []
    try:
        done = subprocess.run([program, *linter["argv"][1:]], cwd=root, env=env, check=False,
                              stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=linter.get("timeout_s", 300))
        if done.returncode not in (0, 1):
            return "ERROR", f"exit code {done.returncode}", []
        found = _group(root, linter, done.stdout.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired:
        return "ERROR", "timeout", []
    except (OSError, ValueError, KeyError, TypeError) as err:
        return "ERROR", f"unreadable output: {type(err).__name__}", []
    if done.returncode == 1 and not found:
        return "ERROR", "exit code 1 without findings", []
    return "PASS", "", found


def run_linters(root: Path, policy: Policy) -> tuple[list[dict[str, str]], list[Finding]]:
    checks, findings = [], []
    for linter in policy.items("linters"):
        status, detail, found = _run(root, linter)
        checks.append({"check": linter["id"], "language": ",".join(linter["languages"]),
                       "status": status, "detail": detail})
        findings += found
    return checks, findings
