# Example shop

React, Express and SQLite (`node:sqlite`, in memory by default). Used by the end-to-end test.

```bash
npm ci && npx playwright install chromium
npm test
npm run build && npm start      # http://127.0.0.1:4173/products
```

`bugs/toast-layer.json` describes a one-line change that reintroduces a real bug: an invisible layer swallows clicks.
