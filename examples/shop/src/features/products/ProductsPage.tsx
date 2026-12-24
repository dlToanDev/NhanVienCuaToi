import { useEffect, useState } from 'react';
import { listProducts } from '../../api/products.ts';
import type { Product } from '../../api/products.ts';
import { AddButton } from './AddButton.tsx';

export function ProductsPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [message, setMessage] = useState('');
  const load = () => listProducts().then(setProducts, () => setMessage('Không tải được sản phẩm'));
  useEffect(() => { void load(); }, []);

  return (
    <main>
      <div className="toolbar">
        <h1>Danh sách</h1>
        <AddButton onResult={(text) => { setMessage(text); void load(); }} />
      </div>
      <button type="button" onClick={() => void load()}>Tải lại</button>
      {products.length === 0 && <p>Chưa có sản phẩm.</p>}
      <ul>{products.map((p) => <li key={p.id}>{p.name}</li>)}</ul>
      <div className="toast-layer" role="status">{message && <div className="toast">{message}</div>}</div>
    </main>
  );
}
