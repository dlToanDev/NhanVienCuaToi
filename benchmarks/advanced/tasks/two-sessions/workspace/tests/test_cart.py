import unittest

from src.cart import subtotal


class CartTest(unittest.TestCase):
    def test_subtotal(self):
        self.assertEqual(subtotal([(100, 2), (50, 1)]), 250)
