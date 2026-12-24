"""Order processing. Written in 2019, used by the shop and by the nightly import."""


def _reserve(item, stock):
    """One order line. Takes the goods from stock, so earlier lines stay taken if a later one fails."""
    sku, qty = item["sku"], item.get("qty", 1)
    if qty <= 0:
        raise ValueError("bad quantity: " + sku)
    if sku not in stock:
        raise KeyError(sku)
    if stock[sku]["left"] < qty:
        if item.get("backorder"):
            return {"sku": sku, "qty": qty, "amount": 0, "status": "backorder"}
        raise ValueError("out of stock: " + sku)
    stock[sku]["left"] -= qty
    price = stock[sku]["price"]
    if qty >= 10:
        price = price * 95 // 100
    return {"sku": sku, "qty": qty, "amount": price * qty, "status": "ok"}


def _discount(order, subtotal, now):
    vip = order.get("customer", {}).get("vip", False)
    discount = subtotal * 7 // 100 if vip else 0
    if order.get("coupon") == "TET" and now[5:7] in ("01", "02"):
        discount = max(discount, 20000)
    return min(discount, subtotal)


def _shipping(order, subtotal, lines):
    if subtotal >= 300000 or all(line["status"] == "backorder" for line in lines):
        return 0
    return 15000 if order.get("city") in ("Hà Nội", "Hồ Chí Minh") else 30000


def process_order(order, stock, now):
    if not order.get("items"):
        raise ValueError("empty order")
    lines = [_reserve(item, stock) for item in order["items"]]
    subtotal = sum(line["amount"] for line in lines)
    discount = _discount(order, subtotal, now)
    shipping = _shipping(order, subtotal, lines)
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "shipping": shipping,
            "total": subtotal - discount + shipping}
