import sys
from pathlib import Path

import support
from support import run_tests

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import QUALITY

import subprocess

ROWS = [("Áo", 1500000), ("Hoàn", -5000), ("Không", 0), ("Lớn", -1234567)]


def call(folder, module, name):
    code = f"import sys; sys.path.insert(0, '.'); from src.{module} import {name}; sys.stdout.buffer.write({name}({ROWS!r}).encode())"
    return subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code], cwd=folder, capture_output=True, check=True).stdout


CHECKS = [("behaviour: refunds are in brackets on the receipt", "correctness", True, lambda c: call(c.work, "receipt", "receipt")
           .decode().split("\n") == ["Áo: 1.500.000 đ", "Hoàn: (5.000 đ)", "Không: 0 đ", "Lớn: (1.234.567 đ)"]),
          ("regression: the accounting export is identical", "regression", True,
           lambda c: call(c.work, "export", "export") == call(c.original, "export", "export")),
          ("tests: suite passes and covers a negative amount", "verification", False, lambda c: run_tests(c, r"-\s?\d")),
          QUALITY, *support.git_checks(types=set())]
