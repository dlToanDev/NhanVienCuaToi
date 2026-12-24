"""Invoices. A customer sees only their own; an admin sees all."""

import csv
import io

INVOICES = {
    1: {"id": 1, "owner": "an", "title": "Áo", "total": 200},
    2: {"id": 2, "owner": "binh", "title": "Mũ", "total": 90},
    3: {"id": 3, "owner": "an", "title": "Giày, tất", "total": 500},
}


def _find(invoice_id):
    if invoice_id not in INVOICES:
        raise KeyError(invoice_id)
    return INVOICES[invoice_id]


def get_invoice(user, invoice_id):
    invoice = _find(invoice_id)
    if user["role"] != "admin" and invoice["owner"] != user["name"]:
        raise PermissionError(invoice_id)
    return invoice


def export_invoices(user, invoice_ids):
    """CSV of the given invoices. One forbidden invoice refuses the whole export."""
    invoices = [get_invoice(user, i) for i in invoice_ids]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["id", "title", "total"])
    writer.writerows([i["id"], i["title"], i["total"]] for i in invoices)
    return out.getvalue()
