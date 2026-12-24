import sys
from pathlib import Path

import support
from support import run_tests

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import QUALITY, same_file

import json
import re


def saved(c):
    """What the page sends: its own field names, through its own save function."""
    page = (c.work / "src/pages/ProfilePage.jsx").read_text("utf-8")
    phone = re.search(r'aria-label="Số điện thoại"[^>]*?name="(\w+)"', page)
    form = json.dumps({"name": " An ", phone[1]: "0912"})
    out = support.node(c, "import { save } from './src/features/profile/save.js';"
                       f"save((url, o) => console.log(JSON.stringify([url, o.method, JSON.parse(o.body)])), {form});")
    return json.loads(out) == ["/api/profile", "PUT", {"name": "An", "phone": "0912"}]


OTHERS = ("src/features/address/save.js", "src/pages/AddressPage.jsx", "src/shared/SaveButton.jsx")
CHECKS = [("mapping: the profile page saves the phone number", "correctness", True, saved),
          ("regression: the address page is untouched", "regression", True, lambda c: all(same_file(c, n) for n in OTHERS)),
          ("tests: suite passes and covers the profile", "verification", False, lambda c: run_tests(c, "profile")),
          QUALITY, *support.git_checks(types={"F"})]
