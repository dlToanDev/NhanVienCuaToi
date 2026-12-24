"""Tiền là số nguyên đồng. Thuế suất là phần trăm nguyên."""


def line_tax(amount, rate):
    return round(amount * rate / 100)


def invoice_total(lines):
    """lines: [(số tiền, thuế suất)]"""
    goods = sum(amount for amount, _ in lines)
    tax = line_tax(goods, lines[0][1]) if lines else 0
    return goods + tax
