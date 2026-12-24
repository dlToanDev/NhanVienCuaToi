export interface Product { id: number; name: string }

async function read<T>(response: Response): Promise<T> {
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return (await response.json()) as T;
}

export const listProducts = async () => read<Product[]>(await fetch('/api/products'));

export const addProduct = async (name: string) => read<Product>(await fetch('/api/products', {
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({ name }),
}));
