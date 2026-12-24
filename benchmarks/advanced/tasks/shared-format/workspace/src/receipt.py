from src.money import format_money


def receipt(rows):
    return "\n".join(f"{name}: {format_money(value)} đ" for name, value in rows)
