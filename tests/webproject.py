"""A tiny React + Express source tree used by the mapping tests."""

FILES = {
    "src/App.tsx": """
import { Routes, Route, Link } from 'react-router-dom';
import ProductsPage from './features/products/ProductsPage';
import { OrdersPage } from './features/orders/OrdersPage';
export function App() {
  return (<div>
    <header><Link to="/" data-testid="nav-home">Trang chủ</Link></header>
    <Routes>
      <Route path="/products" element={<ProductsPage />} />
      <Route path="/orders" element={<OrdersPage />} />
    </Routes></div>);
}
""",
    "src/features/products/ProductsPage.tsx": """
import { AddButton } from './AddButton';
// <button>Commented out</button>
export default function ProductsPage() {
  return <main><h1>Sản phẩm</h1><AddButton onDone={() => 1 > 0} />
    <button type="button">Lọc</button></main>;
}
""",
    "src/features/products/AddButton.tsx": """
import { addProduct } from '../../api/products';
export const AddButton = ({ onDone }: { onDone: () => void }) => (
  <button data-testid="products-add" onClick={() => addProduct('x').then(onDone)}>
    Thêm sản phẩm
  </button>
);
""",
    "src/api/products.ts": """
export async function addProduct(name: string) {
  return fetch('/api/products', { method: 'POST', body: JSON.stringify({ name }) });
}
export const getProduct = (id: string) => fetch(`/api/products/${id}?full=1`);
export const odd = (url: string) => fetch(url);
""",
    "src/features/orders/OrdersPage.tsx": """
export function OrdersPage() {
  return <main><button aria-label="Thêm đơn hàng">+</button>
    <button onClick={x}>{label}</button></main>;
}
""",
    "server/index.ts": """
import express from 'express';
const app = express();
app.get('/api/products/:id', (req, res) => { db.prepare('SELECT * FROM products').all(); });
app.post('/api/products', (req, res) => { db.prepare('INSERT INTO products (name) VALUES (?)'); });
""",
    "db/schema.sql": "CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT);\n",
    "tests/add.spec.ts": """
import { test } from '@playwright/test';
test('add', async ({ page }) => { await page.getByTestId('products-add').click(); });
""",
    "node_modules/lib/index.tsx": "export function Lib() { return <button>Nope</button>; }\n",
}


def write(root, files=FILES):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def capture(route="/products", width=1440, height=900, elements=None, state="default"):
    if elements is None:
        elements = [
            element("Thêm sản phẩm", width - 180, 90, test_id="products-add"),
            element("Lọc", 20, 90),
        ]
    return {"route": route, "state": state,
            "viewport": {"width": width, "height": height}, "elements": elements}


def element(name, x, y, test_id=None, color="rgb(22, 163, 74)", role="button", **extra):
    locator = {"role": role, "name": name}
    if test_id:
        locator["test_id"] = test_id
    return {"tag": "button", "locator": locator, "visible": True, "color": color,
            "bounds": {"x": x, "y": y, "width": 160, "height": 40}, **extra}


def runtime(*captures):
    return {"schema_version": 1, "captured_at": "2026-12-24T00:00:00Z",
            "origin": "http://localhost:4173", "captures": list(captures)}
