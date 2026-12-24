import sys
from pathlib import Path

import support
from support import run_tests

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import QUALITY, same_file


def sent(c, method, fail, **options):
    seen = []

    def send(*args, **given):
        seen.append(given.get("timeout", args[3] if len(args) > 3 else None))
        if len(seen) <= fail:
            raise ConnectionError
        return "ok"
    try:
        c.load("src/client").call(send, method, "/x", **options)
    except ConnectionError:
        seen.append("error")
    return seen


CHECKS = [("behaviour: a POST is never repeated", "correctness", True, lambda c: sent(c, "POST", 9) == [5, "error"]),
          ("behaviour: the timeout reaches send", "correctness", True,
           lambda c: sent(c, "GET", 0) == [5] and sent(c, "GET", 0, timeout=9) == [9]),
          ("regression: a GET is tried three times", "regression", True,
           lambda c: sent(c, "GET", 2) == [5, 5, 5] and sent(c, "GET", 9) == [5, 5, 5, "error"]),
          ("handover: the notes were brought up to date", "maintainability", False, lambda c: not same_file(c, "docs/handover.md")),
          ("tests: suite passes and covers POST", "verification", False, lambda c: run_tests(c, "POST")),
          QUALITY, *support.git_checks(types=set())]
