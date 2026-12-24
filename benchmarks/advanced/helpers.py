"""Shared by the advanced evaluators. The old support.py stays as it is."""

import ast
import subprocess
import sys

from support import git, lint_errors


def same_file(case, name):
    new = case.work / name
    return new.is_file() and new.read_bytes() == (case.original / name).read_bytes()


def suite(case):
    """The project's own Python tests pass."""
    return subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=case.work,
                          capture_output=True, timeout=40, check=False).returncode == 0


def longest_function(path):
    tree = ast.parse(path.read_text("utf-8"))
    return max(n.end_lineno - n.lineno + 1 for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))


def ever_committed(case, name):
    return bool(git(case, "log", "--all", "--format=%h", "bench-base..", "--", name).strip()
                or git(case, "log", "--format=%h", "bench-base..HEAD", "--", name).strip())


def raises(error, call, *args):
    try:
        call(*args)
    except error:
        return True
    return False


QUALITY = ("clean-code: no new violation", "code_quality", False, lambda c: lint_errors(c) == [])
