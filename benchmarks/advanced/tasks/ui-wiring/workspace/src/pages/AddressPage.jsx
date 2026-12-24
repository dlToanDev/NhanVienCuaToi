import { useState } from 'react';
import { save } from '../features/address/save.js';
import { SaveButton } from '../shared/SaveButton.jsx';

export function AddressPage() {
  const [form, setForm] = useState({ street: '', phone: '' });
  const change = (event) => setForm({ ...form, [event.target.name]: event.target.value });
  return (
    <main>
      <h1>Địa chỉ</h1>
      <input aria-label="Đường" name="street" value={form.street} onChange={change} />
      <input aria-label="Số điện thoại" name="phone" value={form.phone} onChange={change} />
      <SaveButton onSave={() => save(fetch, form)} />
    </main>
  );
}
