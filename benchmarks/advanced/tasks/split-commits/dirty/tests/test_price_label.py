import unittest

from src.label import price_label


class PriceLabelTest(unittest.TestCase):
    def test_price(self):
        self.assertEqual(price_label("a", 1000), "A 1,000 đ")
