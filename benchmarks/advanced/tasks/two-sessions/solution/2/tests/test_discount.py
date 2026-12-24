import unittest
from datetime import date

from src.voucher import discount


class DiscountTest(unittest.TestCase):
    def test_discount(self):
        self.assertEqual(discount(999, "KM-15-20261231", date(2026, 12, 31)), 149)
        with self.assertRaises(ValueError):
            discount(999, "KM-15-20261231", date(2027, 1, 1))
