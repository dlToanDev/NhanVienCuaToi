// Tổng cộng = tiền hàng - giảm giá + phí ship
export function summarize(orders) {
  const total = orders.reduce(
    (sum, order) => sum + order.subtotal - order.discount + order.shipping, 0);
  return { count: orders.length, total };
}
