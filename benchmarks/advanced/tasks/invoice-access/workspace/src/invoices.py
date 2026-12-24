"""Invoices. A customer sees only their own; an admin sees all."""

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
