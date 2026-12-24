import { Route, Routes } from 'react-router-dom';
import { AddressPage } from './pages/AddressPage.jsx';
import { ProfilePage } from './pages/ProfilePage.jsx';

export function App() {
  return (
    <Routes>
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/address" element={<AddressPage />} />
    </Routes>
  );
}
