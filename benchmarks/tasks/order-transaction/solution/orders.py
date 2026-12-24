"""Place an order. `conn` is a sqlite3 connection in autocommit mode (isolation_level=None)."""

import sqlite3


class OutOfStock(Exception):
    pass


def place_order(conn: sqlite3.Connection, product_id: int, quantity: int, request_id: str) -> int:
    """Return the order id. The client repeats the same request_id when it retries."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        order = _place(conn, product_id, quantity, request_id)
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return order


def _place(conn: sqlite3.Connection, product_id: int, quantity: int, request_id: str) -> int:
    done = conn.execute("SELECT id FROM orders WHERE request_id = ?", (request_id,)).fetchone()
    if done:
        return done[0]
    changed = conn.execute("UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                           (quantity, product_id, quantity)).rowcount
    if not changed:
        raise OutOfStock
    order = conn.execute("INSERT INTO orders (product_id, quantity, request_id) VALUES (?, ?, ?)",
                         (product_id, quantity, request_id)).lastrowid
    conn.execute("INSERT INTO ledger (order_id, change) VALUES (?, ?)", (order, -quantity))
    return order
