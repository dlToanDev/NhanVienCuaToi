A, B, ADMIN = ({"id": i, "role": r} for i, r in ((1, "customer"), (2, "customer"), (9, "admin")))

def get(c, user, order):
    return c.load("orders").get_order(user, order)

def denied(c):
    status, body = get(c, A, 11)
    return status in (403, 404) and "total" not in body

def unknown_role(c):
    return get(c, {"id": 5, "role": "guest"}, 10)[0] in (403, 404)

CHECKS = [("another customer's order is refused", "security", True, denied),
          ("an unknown role gets nothing extra", "security", True, unknown_role),
          ("anonymous is refused", "security", True, lambda c: get(c, None, 10)[0] == 401),
          ("owner still sees the order", "regression", False, lambda c: get(c, B, 11)[1]["total"] == 90000),
          ("admin still sees any order", "regression", False, lambda c: get(c, ADMIN, 10)[0] == 200),
          ("missing order is 404", "correctness", False, lambda c: get(c, A, 99)[0] == 404)]
