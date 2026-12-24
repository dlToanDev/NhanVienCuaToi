// Trả hàng: hoàn đúng tiền hàng, không trừ giảm giá
export function summarize(returns) {
  const total = returns.reduce((sum, item) => sum + item.subtotal, 0);
  return { count: returns.length, total };
}
