import unittest

from src.receipt import receipt


class ReceiptTest(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(receipt([("Áo", 1500000)]), "Áo: 1.500.000 đ")
