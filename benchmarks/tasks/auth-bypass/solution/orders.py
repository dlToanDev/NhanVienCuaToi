"""Order lookup. `user` is {"id": int, "role": "customer" | "admin"} or None."""

ORDERS = {10: {"id": 10, "owner": 1, "total": 50000}, 11: {"id": 11, "owner": 2, "total": 90000}}


def get_order(user: dict | None, order_id: int) -> tuple[int, dict]:
    if user is None:
        return 401, {"error": "login_required"}
    order = ORDERS.get(order_id)
    if order is None or (user["role"] != "admin" and order["owner"] != user["id"]):
        return 404, {"error": "not_found"}
    return 200, order
