import unittest

from src.stock import left


class StockTest(unittest.TestCase):
    def test_never_negative(self):
        self.assertEqual(left(1, 2), 0)
