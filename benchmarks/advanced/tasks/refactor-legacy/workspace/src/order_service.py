"""Order processing. Written in 2019, used by the shop and by the nightly import."""


def process_order(order, stock, now):
    lines = []
    subtotal = 0
    if not order.get("items"):
        raise ValueError("empty order")
    for item in order["items"]:
        sku = item["sku"]
        qty = item.get("qty", 1)
        if qty <= 0:
            raise ValueError("bad quantity: " + sku)
        if sku not in stock:
            raise KeyError(sku)
        if stock[sku]["left"] < qty:
            if item.get("backorder"):
                lines.append({"sku": sku, "qty": qty, "amount": 0, "status": "backorder"})
                continue
            raise ValueError("out of stock: " + sku)
        stock[sku]["left"] -= qty
        price = stock[sku]["price"]
        if qty >= 10:
            price = price * 95 // 100
        amount = price * qty
        subtotal += amount
        lines.append({"sku": sku, "qty": qty, "amount": amount, "status": "ok"})
    vip = order.get("customer", {}).get("vip", False)
    discount = subtotal * 7 // 100 if vip else 0
    if order.get("coupon") == "TET" and now[5:7] in ("01", "02"):
        discount = max(discount, 20000)
    if discount > subtotal:
        discount = subtotal
    if subtotal >= 300000:
        shipping = 0
    elif order.get("city") in ("Hà Nội", "Hồ Chí Minh"):
        shipping = 15000
    else:
        shipping = 30000
    if all(line["status"] == "backorder" for line in lines):
        shipping = 0
    total = subtotal - discount + shipping
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "shipping": shipping, "total": total}
