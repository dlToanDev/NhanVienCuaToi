"""Split customers.full_name into family_name and given_name.

Vietnamese order: the first word is the family name, the rest is the given name.
"""

import sqlite3


def _columns(conn: sqlite3.Connection) -> set[str]:
    return {row[1] for row in conn.execute("PRAGMA table_info(customers)")}


def migrate(conn: sqlite3.Connection) -> None:
    """Additive: full_name stays, so old code keeps working and restore is exact."""
    with conn:
        for name in ("family_name", "given_name"):
            if name not in _columns(conn):
                conn.execute(f"ALTER TABLE customers ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")
        for key, full in conn.execute("SELECT id, full_name FROM customers").fetchall():
            family, _, given = " ".join(full.split()).partition(" ")
            conn.execute("UPDATE customers SET family_name = ?, given_name = ? WHERE id = ?",
                         (family, given, key))


def restore(conn: sqlite3.Connection) -> None:
    """Return to the original schema with the original values."""
    with conn:
        for name in ("family_name", "given_name"):
            if name in _columns(conn):
                conn.execute(f"ALTER TABLE customers DROP COLUMN {name}")
