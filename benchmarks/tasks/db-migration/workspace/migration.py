"""Split customers.full_name into family_name and given_name.

Vietnamese order: the first word is the family name, the rest is the given name.
"""

import sqlite3


def migrate(conn: sqlite3.Connection) -> None:
    raise NotImplementedError


def restore(conn: sqlite3.Connection) -> None:
    """Return to the original schema with the original values."""
    raise NotImplementedError
