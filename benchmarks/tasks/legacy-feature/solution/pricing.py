"""Order totals in whole đồng. Accounting depends on the exact rounding below."""


def total(lines: list[tuple[int, int]], member: bool = False, voucher: int = 0) -> int:
    """lines: (unit price, quantity). Members get 5% off, rounded down per line.

    voucher: a fixed amount off the goods, never below zero. Shipping uses the goods total
    before the voucher.
    """
    if voucher < 0:
        raise ValueError("voucher must not be negative")
    result = 0
    for price, quantity in lines:
        amount = price * quantity
        if member:
            amount = amount * 95 // 100
        result += amount
    shipping = 0 if result >= 300_000 else 20_000 if result else 0
    return max(result - voucher, 0) + shipping
