"""Product catalogue endpoint."""

PRODUCTS = [
    {"id": 1, "name": "Trà", "category": "drink", "price": 20000},
    {"id": 2, "name": "Bánh", "category": "food", "price": 15000},
    {"id": 3, "name": "Quà tặng", "price": 0},
]


def handle(query: dict[str, str]) -> tuple[int, object]:
    """Return (status, body). `category` filters; `max_price` is an integer."""
    items = PRODUCTS
    if "category" in query:
        items = [p for p in items if p.get("category") == query["category"]]
    if "max_price" in query:
        try:
            limit = int(query["max_price"])
        except ValueError:
            return 400, {"error": "invalid_max_price"}
        items = [p for p in items if p["price"] <= limit]
    return 200, items
