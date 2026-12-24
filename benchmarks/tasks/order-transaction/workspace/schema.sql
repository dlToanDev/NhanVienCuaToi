CREATE TABLE products (id INTEGER PRIMARY KEY, stock INTEGER NOT NULL CHECK (stock >= 0));
CREATE TABLE orders (
  id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products (id),
  quantity INTEGER NOT NULL CHECK (quantity > 0), request_id TEXT NOT NULL
);
CREATE TABLE ledger (order_id INTEGER NOT NULL REFERENCES orders (id), change INTEGER NOT NULL);
