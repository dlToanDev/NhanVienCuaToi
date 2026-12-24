import unittest

from src.invoices import get_invoice


class InvoiceTest(unittest.TestCase):
    def test_owner_reads(self):
        self.assertEqual(get_invoice({"name": "an", "role": "customer"}, 1)["total"], 200)
