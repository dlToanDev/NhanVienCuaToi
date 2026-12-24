import { useState } from 'react';
import { addProduct } from '../../api/products.ts';

export function AddButton({ onResult }: { onResult: (message: string) => void }) {
  const [busy, setBusy] = useState(false);
  const add = async () => {
    setBusy(true);
    try {
      const product = await addProduct(`Sản phẩm ${Date.now()}`);
      onResult(`Đã thêm ${product.name}`);
    } catch {
      onResult('Không thêm được sản phẩm');
    } finally {
      setBusy(false);
    }
  };
  return (
    <button type="button" className="primary" data-testid="products-add" disabled={busy} onClick={() => void add()}>
      Thêm mới
    </button>
  );
}
