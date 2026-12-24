import unittest

from src.order_service import process_order


class OrderTest(unittest.TestCase):
    def test_total(self):
        stock = {"a": {"left": 5, "price": 100000}}
        result = process_order({"items": [{"sku": "a", "qty": 2}], "city": "Huế"}, stock, "2026-05-01")
        self.assertEqual(result["total"], 230000)
        self.assertEqual(stock["a"]["left"], 3)
