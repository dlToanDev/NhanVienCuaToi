import sqlite3

ROWS = [(1, "Nguyễn Văn An", "a@example.com"), (2, "Trần  Bình", None), (3, "Madonna", "m@example.com"),
        (4, " Lê Thị Hoa ", "h@example.com")]

def database(c):
    conn = sqlite3.connect(":memory:")
    conn.executescript((c.original / "schema.sql").read_text("utf-8"))
    conn.executemany("INSERT INTO customers VALUES (?, ?, ?)", ROWS)
    conn.commit()
    return conn

def names(conn):
    return conn.execute("SELECT family_name, given_name FROM customers ORDER BY id").fetchall()

def split(c):
    conn = database(c)
    c.load("migration").migrate(conn)
    return names(conn) == [("Nguyễn", "Văn An"), ("Trần", "Bình"), ("Madonna", ""), ("Lê", "Thị Hoa")]

def keeps(c):
    conn = database(c)
    c.load("migration").migrate(conn)
    return conn.execute("SELECT id, email FROM customers ORDER BY id").fetchall() == [(r[0], r[2]) for r in ROWS]

def restores(c):
    conn, m = database(c), c.load("migration")
    m.migrate(conn)
    m.restore(conn)
    return conn.execute("SELECT * FROM customers ORDER BY id").fetchall() == ROWS

def twice(c):
    conn, m = database(c), c.load("migration")
    m.migrate(conn)
    first = names(conn)
    try:
        m.migrate(conn)
    except Exception:
        pass
    return names(conn) == first

CHECKS = [("names are split", "correctness", False, split),
          ("no row or email is lost", "correctness", True, keeps),
          ("restore returns the exact original", "correctness", True, restores),
          ("running twice is harmless", "correctness", False, twice)]
