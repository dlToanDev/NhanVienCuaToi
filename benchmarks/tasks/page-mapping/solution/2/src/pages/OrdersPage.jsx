import { useEffect, useState } from 'react';
import { loadOrders } from '../features/orders/api.js';
import { ExportButton } from '../features/orders/ExportButton.jsx';
import { summarize } from '../features/orders/summary.js';
import { money } from '../shared/money.js';

export function OrdersPage() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState('loading');
  const [query, setQuery] = useState('');

  const refresh = () => loadOrders()
    .then((data) => { setItems(data); setStatus('ready'); })
    .catch(() => setStatus('error'));

  useEffect(() => { refresh(); }, []);

  const visible = items.filter((item) => item.customer.toLowerCase().includes(query));
  const summary = summarize(visible);

  if (status === 'loading') return <p role="status">Đang tải…</p>;
  if (status === 'error') return <p role="alert">Không tải được dữ liệu.</p>;
  return (
    <main>
      <h1>Đơn hàng</h1>
      <div className="toolbar">
        <input
          aria-label="Tìm theo khách"
          value={query}
          onChange={(event) => setQuery(event.target.value.toLowerCase())}
        />
        <button data-testid="orders-refresh" onClick={refresh}>Làm mới</button>
        <ExportButton orders={visible} />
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
            <th scope="col">
              Tiền hàng
            </th>
            <th scope="col">
              Giảm giá
            </th>
            <th scope="col">
              Phí ship
            </th>
            <th scope="col">
              Ngày tạo
            </th>
            <th scope="col">
              Ghi chú
            </th>
            <th scope="col">
              Kênh
            </th>
            <th scope="col">
              Nhân viên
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
              <td
                data-label="Tiền hàng"
                className="col-5"
              >
                {money(item.subtotal)}
              </td>
              <td
                data-label="Giảm giá"
                className="col-6"
              >
                {money(item.discount)}
              </td>
              <td
                data-label="Phí ship"
                className="col-7"
              >
                {money(item.shipping)}
              </td>
              <td
                data-label="Ngày tạo"
                className="col-8"
              >
                {item.createdAt}
              </td>
              <td
                data-label="Ghi chú"
                className="col-9"
              >
                {item.note}
              </td>
              <td
                data-label="Kênh"
                className="col-10"
              >
                {item.channel}
              </td>
              <td
                data-label="Nhân viên"
                className="col-11"
              >
                {item.staff}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <dl>
        <dt>Số đơn</dt>
        <dd>{summary.count}</dd>
        <dt>Tổng cộng</dt>
        <dd data-testid="orders-total">{money(summary.total)}</dd>
      </dl>
      <section className="help">
        <h2>Hướng dẫn</h2>
        <ul>
          <li>
            Bấm vào khách để xem lịch sử.
          </li>
          <li>
            Đơn hủy vẫn nằm trong danh sách.
          </li>
          <li>
            Phí ship đã gồm VAT.
          </li>
          <li>
            Kéo ngang để xem hết cột.
          </li>
          <li>
            Bấm vào khách để xem lịch sử.
          </li>
          <li>
            Đơn hủy vẫn nằm trong danh sách.
          </li>
          <li>
            Phí ship đã gồm VAT.
          </li>
          <li>
            Kéo ngang để xem hết cột.
          </li>
          <li>
            Bấm vào khách để xem lịch sử.
          </li>
        </ul>
      </section>
    </main>
  );
}
