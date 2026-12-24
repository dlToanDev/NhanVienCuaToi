import { useEffect, useState } from 'react';
import { loadReturns } from '../features/returns/api.js';
import { summarize } from '../features/returns/summary.js';
import { money } from '../shared/money.js';

export function ReturnsPage() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState('loading');
  const [query, setQuery] = useState('');

  const refresh = () => loadReturns()
    .then((data) => { setItems(data); setStatus('ready'); })
    .catch(() => setStatus('error'));

  useEffect(() => { refresh(); }, []);

  const visible = items.filter((item) => item.customer.toLowerCase().includes(query));
  const summary = summarize(visible);

  if (status === 'loading') return <p role="status">Đang tải…</p>;
  if (status === 'error') return <p role="alert">Không tải được dữ liệu.</p>;
  return (
    <main>
      <h1>Trả hàng</h1>
      <div className="toolbar">
        <input
          aria-label="Tìm theo khách"
          value={query}
          onChange={(event) => setQuery(event.target.value.toLowerCase())}
        />
        <button data-testid="returns-refresh" onClick={refresh}>Làm mới</button>
      </div>
      <table>
        <thead>
          <tr>
            <th scope="col">
              Mã
            </th>
            <th scope="col">
              Khách
            </th>
            <th scope="col">
              Điện thoại
            </th>
            <th scope="col">
              Địa chỉ
            </th>
            <th scope="col">
              Trạng thái
            </th>
          </tr>
        </thead>
        <tbody>
          {visible.map((item) => (
            <tr key={item.id}>
              <td
                data-label="Mã"
                className="col-0"
              >
                {item.id}
              </td>
              <td
                data-label="Khách"
                className="col-1"
              >
                {item.customer}
              </td>
              <td
                data-label="Điện thoại"
                className="col-2"
              >
                {item.phone}
              </td>
              <td
                data-label="Địa chỉ"
                className="col-3"
              >
                {item.address}
              </td>
              <td
                data-label="Trạng thái"
                className="col-4"
              >
                {item.status}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <dl>
        <dt>Số đơn</dt>
        <dd>{summary.count}</dd>
        <dt>Tổng cộng</dt>
        <dd data-testid="returns-total">{money(summary.total)}</dd>
      </dl>
    </main>
  );
}
