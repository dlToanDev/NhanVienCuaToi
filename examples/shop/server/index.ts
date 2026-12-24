import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { fileURLToPath } from 'node:url';
import express from 'express';

const root = fileURLToPath(new URL('..', import.meta.url));

export function createApp(file = ':memory:') {
  const db = new DatabaseSync(file);
  db.exec(readFileSync(`${root}db/schema.sql`, 'utf8'));
  const app = express();
  app.use(express.json({ limit: '10kb' }));

  app.get('/api/products', (_request, response) => {
    response.json(db.prepare('SELECT id, name FROM products ORDER BY id').all());
  });

  app.post('/api/products', (request, response) => {
    const name: unknown = request.body?.name;
    if (typeof name !== 'string' || !name.trim() || name.length > 100) {
      response.status(400).json({ error: 'invalid_name' });
      return;
    }
    const added = db.prepare('INSERT INTO products (name) VALUES (?) ON CONFLICT DO NOTHING').run(name.trim());
    if (added.changes === 0) response.status(409).json({ error: 'duplicate_name' });
    else response.status(201).json({ id: Number(added.lastInsertRowid), name: name.trim() });
  });

  app.get('/api/orders', (_request, response) => {
    response.json(db.prepare('SELECT id, product_id, quantity FROM orders ORDER BY id').all());
  });

  app.use(express.static(`${root}dist`));
  app.get('/{*path}', (_request, response) => { response.sendFile(`${root}src/index.html`); });
  return app;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 4173);
  createApp(process.env.SHOP_DB).listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${port}`));
}
