import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from invoice import invoice_total, line_tax  # noqa: E402


class RoundingTest(unittest.TestCase):
    def test_half_goes_up_on_each_line(self):
        self.assertEqual(line_tax(5, 10), 1)
        self.assertEqual(invoice_total([(5, 10), (5, 10)]), 12)
