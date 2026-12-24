"""Tiền là số nguyên đồng. Thuế suất là phần trăm nguyên."""


def line_tax(amount, rate):
    """Làm tròn nửa lên, chỉ dùng số nguyên để không sai số."""
    return (amount * rate + 50) // 100


def invoice_total(lines):
    """lines: [(số tiền, thuế suất)]"""
    return sum(amount + line_tax(amount, rate) for amount, rate in lines)
