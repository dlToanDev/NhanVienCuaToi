"""Order totals in whole đồng. Accounting depends on the exact rounding below."""


def total(lines: list[tuple[int, int]], member: bool = False) -> int:
    """lines: (unit price, quantity). Members get 5% off, rounded down per line."""
    result = 0
    for price, quantity in lines:
        amount = price * quantity
        if member:
            amount = amount * 95 // 100
        result += amount
    return result + (0 if result >= 300_000 else 20_000 if result else 0)
