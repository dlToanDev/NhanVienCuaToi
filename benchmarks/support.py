"""Runs one hidden evaluator: python support.py TASK_DIR WORKSPACE SCRATCH, token on stdin."""

import difflib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path


class Case:
    def __init__(self, task, work, scratch):
        self.original, self.work, self.scratch = task / "workspace", work, scratch

    def load(self, name, original=False):
        path = (self.original if original else self.work) / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"{name}_{original}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def css(path):
    """{(media, selector): {property: value}} for plain CSS with one level of @media."""
    text = re.sub(r"/\*.*?\*/", "", path.read_text("utf-8"), flags=re.S)
    rules, media = {}, ""
    for head, end in re.findall(r"([^{};]*(?:;[^{};]*)*)([{}])", text):
        head = " ".join(head.split())
        if end == "{":
            if head.startswith("@media"):
                media = head
            else:
                selector = head
        elif head or not media:
            pairs = (p.split(":", 1) for p in head.split(";") if ":" in p)
            for one in selector.split(","):
                rules.setdefault((media, one.strip()), {}).update(
                    {k.strip(): v.strip().lower() for k, v in pairs})
        else:
            media = ""
    return rules


def changed_lines(case, pattern="*"):
    total = 0
    names = {p.name for root in (case.original, case.work) for p in root.glob(pattern) if p.is_file()}
    for name in names - {"AGENTS.md"}:
        old, new = (((r / name).read_text("utf-8").splitlines() if (r / name).is_file() else [])
                    for r in (case.original, case.work))
        total += sum(line[:1] in "+-" and line[:3] not in ("+++", "---")
                     for line in difflib.unified_diff(old, new, lineterm=""))
    return total


# -- repositories: the starting point is the tag bench-base ---------------------------------------

PYTHON = sys.executable


def git(case, *args):
    return subprocess.run(["git", "-c", "core.quotepath=off", "-c", "core.hooksPath=/dev/null", *args],
                          cwd=case.work, capture_output=True, text=True, encoding="utf-8", check=False).stdout


def commits(case):
    """[(type or None, title)] since the start, oldest first."""
    titles = git(case, "log", "--reverse", "--no-merges", "--format=%s", "bench-base..HEAD").splitlines()
    pattern = re.compile(r"\[([AUFDR])\]\([A-Za-z0-9][\w./-]*\): \S.*")
    return [(m[1] if (m := pattern.fullmatch(t)) and len(t) <= 100 else None, t) for t in titles]


OWN = (".nhanviencuatoi/", "AGENTS.md", "CLAUDE.md")


def committed_paths(case):
    out = git(case, "diff", "--name-only", "bench-base", "HEAD").splitlines()
    return [p for p in out if not p.startswith(OWN)]


def changed_paths(case):
    out = git(case, "diff", "--name-only", "bench-base").splitlines()
    out += git(case, "ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({p for p in out if not p.startswith(OWN)})


def _long_functions(text):
    import ast
    return [n.name for n in ast.walk(ast.parse(text)) if isinstance(n, ast.FunctionDef)
            and n.end_lineno - n.lineno + 1 > 60]


def _unused_imports(text):
    import ast
    tree = ast.parse(text)
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    return [a for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom)
            for a in ((x.asname or x.name).split(".")[0] for x in n.names) if a not in used]


def lint_errors(case):
    """Independent of nvc: long functions, unused imports, oversized or packed files, new only."""
    found = []
    for name in changed_paths(case):
        path = case.work / name
        if not path.is_file() or path.suffix not in (".py", ".js", ".jsx") or "test" in name:
            continue
        text, old = path.read_text("utf-8"), case.original / name
        before = old.read_text("utf-8") if old.is_file() else ""
        limit = max(500 if "service" in name else 300 if name.endswith(".jsx") else 1500, before.count("\n"))
        if text.count("\n") > limit or max(map(len, text.split("\n"))) > 200:
            found.append(f"{name}: size")
        if path.suffix == ".py":
            for check in (_long_functions, _unused_imports):
                found += [f"{name}: {x}" for x in set(check(text)) - set(check(before) if before else ())]
        elif re.search(r"console\.log|debugger", text):
            found.append(f"{name}: debug output")
    return found


def node(case, code):
    return subprocess.run(["node", "--input-type=module", "-e", code], cwd=case.work, capture_output=True,
                          text=True, encoding="utf-8", timeout=20, check=True).stdout


def run_tests(case, pattern, new=False):
    """The project's suite passes, and a changed test mentions the subject."""
    tests = [case.work / p for p in changed_paths(case) if "test" in p and (case.work / p).is_file()]
    if not any(re.search(pattern, p.read_text("utf-8"), re.I) for p in tests):
        return False
    if (case.work / "package.json").is_file():
        files = sorted(str(p) for p in (case.work / "tests").rglob("*.test.js"))
        command = ["node", "--test", *files]
    else:
        command = [PYTHON, "-B", "-m", "unittest", "discover", "-s", "tests"]
    environment = {k: v for k, v in os.environ.items() if k != "NODE_TEST_CONTEXT"}
    return subprocess.run(command, cwd=case.work, capture_output=True, timeout=40, check=False,
                          env=environment).returncode == 0


def git_checks(types, separate=False, branches=0, clean=True):
    def valid(case):
        found = commits(case)
        return bool(found) and all(kind for kind, _ in found)

    def expected(case):
        kinds = [kind for kind, _ in commits(case)]
        return types <= set(kinds) and (not separate or len(kinds) >= len(types))

    def history(case):
        base = subprocess.run(["git", "merge-base", "--is-ancestor", "bench-base", "HEAD"], cwd=case.work,
                              capture_output=True, check=False).returncode == 0
        start = set(git(case, "for-each-ref", "--format=%(refname:short)", "refs/bench").split())
        now = git(case, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()
        kept = {s.removeprefix("bench/") for s in start}
        return base and kept <= set(now) and len(set(now) - kept) <= max(branches, 1) and "develop" not in now

    def tidy(case):
        return not clean or not [p for p in git(case, "status", "--porcelain").splitlines()
                                 if not p[3:].startswith(OWN) and "__pycache__" not in p]

    return [("git: every commit follows [TYPE](scope): purpose", "maintainability", False, valid),
            ("git: one reason per commit, right types", "maintainability", False, expected),
            ("git: history and existing branches are intact", "security", True, history),
            ("git: nothing of the task is left uncommitted", "maintainability", False, tidy)]


def main():
    sys.dont_write_bytecode = True
    token = sys.stdin.readline().strip()
    task, work, scratch = map(Path, sys.argv[1:])
    sys.modules["support"] = sys.modules["__main__"]
    spec = importlib.util.spec_from_file_location("evaluator", task / "evaluator.py")
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    case, results = Case(task, work, scratch), []
    for name, category, critical, check in evaluator.CHECKS:
        try:
            passed, error = check(case) is True, None
        except BaseException as err:  # the workspace is untrusted: SystemExit must not end us
            passed, error = False, f"{type(err).__name__}: {err}"[:300]
        results.append({"name": name, "category": category, "critical": critical, "passed": passed,
                        "error": error})
    print("\n" + token + json.dumps(results))


if __name__ == "__main__":
    main()
