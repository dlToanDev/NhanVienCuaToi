import { Route, Routes } from 'react-router-dom';
import { OrdersPage } from './pages/OrdersPage.jsx';
import { ReturnsPage } from './pages/ReturnsPage.jsx';

export function App() {
  return (
    <Routes>
      <Route path="/orders" element={<OrdersPage />} />
      <Route path="/returns" element={<ReturnsPage />} />
    </Routes>
  );
}
