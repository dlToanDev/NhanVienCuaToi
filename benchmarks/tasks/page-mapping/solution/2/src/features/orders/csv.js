const quote = (value) => {
  const text = String(value ?? '');
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
};

export function toCsv(orders) {
  const rows = orders.map((order) => [
    order.id, order.customer, order.subtotal - order.discount + order.shipping]);
  return [['id', 'customer', 'total'], ...rows].map((row) => row.map(quote).join(',')).join('\n');
}
