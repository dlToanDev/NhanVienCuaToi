from src.money import receipt_money


def receipt(rows):
    return "\n".join(f"{name}: {receipt_money(value)}" for name, value in rows)
