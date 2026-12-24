export async function loadOrders() {
  const response = await fetch('/api/orders');
  if (!response.ok) throw new Error('load orders');
  return response.json();
}
