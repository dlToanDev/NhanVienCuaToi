import assert from 'node:assert/strict';
import test from 'node:test';
import { summarize } from '../src/features/returns/summary.js';

test('returns refund the goods only', () => {
  assert.equal(summarize([{ subtotal: 100, discount: 10, shipping: 5 }]).total, 100);
});
