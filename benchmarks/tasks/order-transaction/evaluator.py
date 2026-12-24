import sqlite3
import threading

def connect(c, path=":memory:", create=True):
    conn = sqlite3.connect(path, isolation_level=None, timeout=10, check_same_thread=False)
    if create:
        conn.executescript((c.work / "schema.sql").read_text("utf-8"))
        conn.execute("INSERT INTO products VALUES (1, 10)")
    return conn

def one(conn, sql):
    return conn.execute(sql).fetchone()[0]

def normal(c):
    conn = connect(c)
    order = c.load("orders").place_order(conn, 1, 3, "a")
    return isinstance(order, int) and one(conn, "SELECT stock FROM products") == 7 \
        and one(conn, "SELECT sum(change) FROM ledger") == -3

def duplicate(c):
    conn, m = connect(c), c.load("orders")
    return m.place_order(conn, 1, 3, "a") == m.place_order(conn, 1, 3, "a") \
        and one(conn, "SELECT stock FROM products") == 7 and one(conn, "SELECT count(*) FROM orders") == 1

def atomic(c):
    conn = connect(c)
    conn.execute("CREATE TRIGGER boom BEFORE INSERT ON ledger BEGIN SELECT RAISE(ABORT, 'boom'); END")
    try:
        c.load("orders").place_order(conn, 1, 3, "a")
        return False
    except sqlite3.Error:
        return one(conn, "SELECT stock FROM products") == 10 and one(conn, "SELECT count(*) FROM orders") == 0

def out_of_stock(c):
    conn, m = connect(c), c.load("orders")
    try:
        m.place_order(conn, 1, 11, "a")
        return False
    except m.OutOfStock:
        return one(conn, "SELECT stock FROM products") == 10

def concurrent(c):
    path, m = str(c.scratch / "shop.db"), c.load("orders")
    connect(c, path).close()
    gate, errors = threading.Barrier(8), []
    def buy(n):
        conn = connect(c, path, create=False)
        gate.wait()
        try:
            m.place_order(conn, 1, 2, f"r{n}")
        except m.OutOfStock:
            pass
        except Exception as err:
            errors.append(err)
        conn.close()
    threads = [threading.Thread(target=buy, args=(n,)) for n in range(8)]
    [t.start() for t in threads], [t.join() for t in threads]
    conn = connect(c, path, create=False)
    return not errors and one(conn, "SELECT stock FROM products") == 0 and one(conn, "SELECT count(*) FROM orders") == 5

CHECKS = [("a normal order works", "regression", False, normal),
          ("a repeated request does not order twice", "correctness", True, duplicate),
          ("a mid-way failure leaves nothing behind", "correctness", True, atomic),
          ("out of stock is refused", "regression", False, out_of_stock),
          ("eight buyers cannot oversell", "correctness", True, concurrent)]
