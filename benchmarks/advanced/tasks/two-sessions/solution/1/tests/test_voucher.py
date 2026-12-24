import unittest
from datetime import date

from src.voucher import parse


class ParseTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse("KM-15-20261231"), (15, date(2026, 12, 31)))
        with self.assertRaises(ValueError):
            parse("KM-0-20261231")
