import { useEffect, useState } from 'react';

interface Order { id: number; product_id: number; quantity: number }

export function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  useEffect(() => {
    void fetch('/api/orders').then((r) => r.json() as Promise<Order[]>).then(setOrders);
  }, []);
  return (
    <main>
      <div className="toolbar">
        <h1>Đơn đã đặt</h1>
        <button type="button" className="primary" onClick={() => print()}>In danh sách</button>
      </div>
      <p>{orders.length} đơn</p>
    </main>
  );
}
