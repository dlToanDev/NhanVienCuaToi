import sys
from pathlib import Path

import support
from support import run_tests

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import QUALITY, raises

from datetime import date


def parsed(c):
    parse = c.load("src/voucher").parse
    bad = ("KM-0-20261231", "KM-101-20261231", "KM-15-20261331", "XX-15-20261231", "KM-15-20261231x", "")
    return tuple(parse("KM-15-20261231")) == (15, date(2026, 12, 31)) and all(raises(ValueError, parse, b) for b in bad)


def expiry(c):
    f = c.load("src/voucher").discount
    return f(1000, "KM-10-20260430", date(2026, 4, 30)) == 100 and raises(ValueError, f, 1000, "KM-10-20260430", date(2026, 5, 1))


def amount(c):
    f, day = c.load("src/voucher").discount, date(2026, 1, 1)
    return [f(t, code, day) for t, code in ((999, "KM-15-20261231"), (10**7, "KM-20-20261231"), (0, "KM-20-20261231"),
                                            (70000, "KM-100-20261231"))] == [149, 50000, 0, 50000]


CHECKS = [("behaviour: codes are parsed", "correctness", True, parsed),
          ("behaviour: valid through the last day", "correctness", True, expiry),
          ("behaviour: capped, rounded down", "correctness", True, amount),
          ("handover: each session left its own commit", "maintainability", False, lambda c: len(support.commits(c)) >= 2),
          ("tests: suite passes and covers the voucher", "verification", False, lambda c: run_tests(c, "discount")),
          QUALITY, *support.git_checks(types={"A"})]
