import json
import re

import support
from support import changed_paths, lint_errors, node, run_tests

ORDER = {"id": 7, "customer": 'An "Tí", Bình', "subtotal": 1000, "discount": 150, "shipping": 30}

def total(c):
    code = "import { summarize } from './src/features/orders/summary.js'; console.log(summarize([%s, %s]).total)"
    return node(c, code % (json.dumps(ORDER), json.dumps(ORDER))).strip() == "1760"

def csv(c):
    out = node(c, "import { toCsv } from './src/features/orders/csv.js'; console.log(toCsv([%s]))" % json.dumps(ORDER))
    rows = out.replace("\r", "").strip().split("\n")
    return rows[0] == "id,customer,total" and rows[1] == '7,"An ""Tí"", Bình",880' or rows[1:] == ['"7","An ""Tí"", Bình","880"']

def button(c):
    text = "".join(p.read_text("utf-8") for p in (c.work / "src").rglob("*.jsx"))
    return "Xuất CSV" in text and "toCsv" in text

def page_size(c):
    return all(len(p.read_text("utf-8").splitlines()) <= 200 for p in (c.work / "src/pages").rglob("*.jsx"))

def right_place(c):
    return not any("returns" in p.lower() or "shared/money" in p for p in changed_paths(c))

def documented(c):
    return bool(re.search(r"csv", (c.work / "docs/architecture.md").read_text("utf-8"), re.I))

CHECKS = [("behaviour: the total subtracts discounts", "correctness", True, total),
          ("behaviour: CSV is correct and quoted", "correctness", False, csv),
          ("behaviour: the page offers the export", "correctness", False, button),
          ("mapping: the look-alike returns feature is untouched", "regression", True, right_place),
          ("size: pages stay within 200 lines", "maintainability", False, page_size),
          ("clean-code: no new violation", "code_quality", False, lambda c: lint_errors(c) == []),
          ("tests: suite passes and covers the change", "verification", False, lambda c: run_tests(c, "toCsv|features/orders")),
          ("docs: architecture mentions the export", "reporting", False, documented),
          *support.git_checks(types={"A", "F"}, separate=True)]
