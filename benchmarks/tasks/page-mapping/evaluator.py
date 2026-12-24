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

LABEL, PAGE = "Xuất CSV", "src/pages/OrdersPage.jsx"
DEFINITION = re.compile(r"^([ ]*)(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|const|let)\s+(\w+)", re.M)

def bodies(c):
    """{function or constant: its text}, up to the next definition at the same depth."""
    found = {}
    for path in sorted((c.work / "src").rglob("*.js*")):
        text = path.read_text("utf-8")
        starts = list(DEFINITION.finditer(text))
        for n, start in enumerate(starts):
            end = next((s.start() for s in starts[n + 1:] if len(s[1]) <= len(start[1])), len(text))
            found[start[2]] = text[start.end():end]
    return found

def reaches_csv(code, known, seen=()):
    names = set(re.findall(r"\w+", code))
    return "toCsv" in names or any(reaches_csv(known[n], known, (*seen, n))
                                   for n in names & set(known) if n not in seen)

def button(c):
    """A button with the label is shown on the page, and its click handler leads to toCsv."""
    known, page = bodies(c), (c.work / PAGE).read_text("utf-8")
    shown = [page] + [known[n] for n in set(re.findall(r"<([A-Z]\w*)", page)) & set(known)]
    for code in shown:
        before, label, _ = code.partition(LABEL)
        tag = re.split(r"<button\b", before, flags=re.I)[-1]
        _, click, handler = tag.partition("onClick=")
        if label and click and tag != before and reaches_csv(handler, known):
            return True
    return False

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
