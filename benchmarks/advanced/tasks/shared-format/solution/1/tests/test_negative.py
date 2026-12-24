import unittest

from src.export import export
from src.receipt import receipt


class NegativeTest(unittest.TestCase):
    def test_receipt_uses_brackets_and_export_keeps_the_minus(self):
        self.assertEqual(receipt([("Hoàn", -5000)]), "Hoàn: (5.000 đ)")
        self.assertEqual(export([("Hoàn", -5000)]), "Hoàn;-5.000\r\n")
