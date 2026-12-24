import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from invoice import invoice_total  # noqa: E402


class InvoiceTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(invoice_total([(1000, 10)]), 1100)
