import { useState } from 'react';
import { save } from '../features/profile/save.js';
import { SaveButton } from '../shared/SaveButton.jsx';

export function ProfilePage() {
  const [form, setForm] = useState({ name: '', tel: '' });
  const change = (event) => setForm({ ...form, [event.target.name]: event.target.value });
  return (
    <main>
      <h1>Hồ sơ</h1>
      <input aria-label="Tên" name="name" value={form.name} onChange={change} />
      <input aria-label="Số điện thoại" name="tel" value={form.tel} onChange={change} />
      <SaveButton onSave={() => save(fetch, form)} />
    </main>
  );
}
