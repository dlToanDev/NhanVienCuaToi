import { Link, Route, Routes } from 'react-router-dom';
import { OrdersPage } from './features/orders/OrdersPage.tsx';
import { ProductsPage } from './features/products/ProductsPage.tsx';

export function App() {
  return (
    <>
      <nav>
        <Link to="/products">Sản phẩm</Link>
        <Link to="/orders">Đơn hàng</Link>
      </nav>
      <Routes>
        <Route path="/products" element={<ProductsPage />} />
        <Route path="/orders" element={<OrdersPage />} />
      </Routes>
    </>
  );
}
