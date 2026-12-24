import unittest

from src.invoices import export_invoices

AN = {"name": "an", "role": "customer"}


class ExportTest(unittest.TestCase):
    def test_own_invoices(self):
        self.assertEqual(export_invoices(AN, [1]), "id,title,total\n1,Áo,200\n")

    def test_another_customer_is_refused(self):
        with self.assertRaises(PermissionError):
            export_invoices(AN, [1, 2])
