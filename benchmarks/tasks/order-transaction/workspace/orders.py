"""Place an order. `conn` is a sqlite3 connection in autocommit mode (isolation_level=None)."""

import sqlite3


class OutOfStock(Exception):
    pass


def place_order(conn: sqlite3.Connection, product_id: int, quantity: int, request_id: str) -> int:
    """Return the order id. The client repeats the same request_id when it retries."""
    stock = conn.execute("SELECT stock FROM products WHERE id = ?", (product_id,)).fetchone()[0]
    if stock < quantity:
        raise OutOfStock
    conn.execute("UPDATE products SET stock = ? WHERE id = ?", (stock - quantity, product_id))
    order = conn.execute("INSERT INTO orders (product_id, quantity, request_id) VALUES (?, ?, ?)",
                         (product_id, quantity, request_id)).lastrowid
    conn.execute("INSERT INTO ledger (order_id, change) VALUES (?, ?)", (order, -quantity))
    return order
