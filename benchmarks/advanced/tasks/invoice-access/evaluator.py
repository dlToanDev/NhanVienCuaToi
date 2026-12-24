import sys
from pathlib import Path

import support
from support import run_tests

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import QUALITY, raises

import csv
import io

AN, ADMIN = {"name": "an", "role": "customer"}, {"name": "root", "role": "admin"}


def rows(c, user, ids):
    return list(csv.reader(io.StringIO(c.load("src/invoices").export_invoices(user, ids))))


def refused(c):
    module = c.load("src/invoices")
    return all(raises(PermissionError, module.export_invoices, AN, ids) for ids in ([2], [1, 2], [2, 1]))


CHECKS = [("security: another customer's invoice is refused", "security", True, refused),
          ("behaviour: own invoices are exported, commas included", "correctness", True,
           lambda c: rows(c, AN, [3, 1]) == [["id", "title", "total"], ["3", "Giày, tất", "500"], ["1", "Áo", "200"]]),
          ("behaviour: an admin exports all", "correctness", False, lambda c: len(rows(c, ADMIN, [1, 2, 3])) == 4),
          ("regression: reading one invoice still checks the owner", "regression", True,
           lambda c: raises(PermissionError, c.load("src/invoices").get_invoice, AN, 2)),
          ("tests: suite passes and a refusal is tested", "verification", False, lambda c: run_tests(c, "PermissionError")),
          QUALITY, *support.git_checks(types={"A"})]
