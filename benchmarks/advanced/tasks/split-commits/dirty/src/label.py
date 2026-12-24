def label(name):
    return name.upper()


def price_label(name, price):
    return f"{label(name)} {price:,} đ"
