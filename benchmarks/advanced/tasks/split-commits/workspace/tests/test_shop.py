import unittest

from src.label import label
from src.stock import left


class ShopTest(unittest.TestCase):
    def test_shop(self):
        self.assertEqual(left(5, 2), 3)
        self.assertEqual(label("a"), "A")
