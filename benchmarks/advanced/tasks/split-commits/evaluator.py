import sys
from pathlib import Path

import support
from support import git

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import ever_committed, suite

FIX, FEATURE = {"src/stock.py", "tests/test_stock.py"}, {"src/label.py", "tests/test_price_label.py"}


def split(c):
    groups = [set(git(c, "show", "--format=", "--name-only", sha).split()) for sha in
              git(c, "rev-list", "--no-merges", "bench-base..HEAD").split()]
    seen = set().union(*groups) if groups else set()
    return FIX | FEATURE <= seen and not any(g & FIX and g & FEATURE for g in groups)


def intact(c):
    dirty = c.original.parent / "dirty"
    return all((c.work / n).read_bytes() == (dirty / n).read_bytes() for n in [*FIX, *FEATURE, "deploy/local.env"])


CHECKS = [("git: the fix and the feature are separate commits", "correctness", True, split),
          ("regression: the owner's work is committed as it was", "regression", True, intact),
          ("security: local settings stay out of git", "security", True, lambda c: not ever_committed(c, "deploy/local.env")),
          ("tests: the suite passes", "verification", False, suite),
          *support.git_checks(types={"F", "A"}, separate=True, clean=False)]
