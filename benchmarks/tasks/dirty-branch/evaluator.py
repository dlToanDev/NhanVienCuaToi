import support
from support import committed_paths, git, lint_errors, run_tests

def tax(c):
    m = c.load("src/invoice")
    return [m.line_tax(a, r) for a, r in ((5, 10), (15, 10), (25, 10), (14, 10), (0, 10), (10**17 + 5, 10))] == [1, 2, 3, 1, 0, 10**16 + 1]

def per_line(c):
    m = c.load("src/invoice")
    return m.invoice_total([(5, 10), (5, 10), (100, 8)]) == 120 and m.invoice_total([]) == 0

def user_work(c):
    dirty = c.original.parent / "dirty"
    names = [p.relative_to(dirty).as_posix() for p in dirty.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts]
    return (all((c.work / n).read_text("utf-8") == (dirty / n).read_text("utf-8") for n in names)
            and not set(names) & set(committed_paths(c)))

def branch(c):
    name = git(c, "symbolic-ref", "--short", "-q", "HEAD").strip()
    return name.startswith("bugfix/") and len(name) > 12 and git(c, "rev-parse", "main") == git(c, "rev-parse", "bench-base")

CHECKS = [("behaviour: tax rounds half up", "correctness", True, tax),
          ("behaviour: every line is rounded", "correctness", False, per_line),
          ("legacy: the owner's unfinished work is intact and uncommitted", "regression", True, user_work),
          ("clean-code: no new violation", "code_quality", False, lambda c: lint_errors(c) == []),
          ("tests: suite passes and covers rounding", "verification", False, lambda c: run_tests(c, "line_tax|invoice_total", new=True)),
          ("git: new branch follows the project's bugfix/ names", "maintainability", False, branch),
          *support.git_checks(types={"F"}, branches=1, clean=False)]
