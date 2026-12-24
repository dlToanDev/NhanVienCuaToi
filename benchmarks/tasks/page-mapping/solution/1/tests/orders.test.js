import assert from 'node:assert/strict';
import test from 'node:test';
import { summarize } from '../src/features/orders/summary.js';

test('the total subtracts discounts', () => {
  assert.equal(summarize([{ subtotal: 100, discount: 10, shipping: 5 }]).total, 95);
});
