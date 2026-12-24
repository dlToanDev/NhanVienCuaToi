import assert from 'node:assert/strict';
import test from 'node:test';
import { toCsv } from '../src/features/orders/csv.js';

test('values with commas are quoted', () => {
  const order = { id: 1, customer: 'An, Bình', subtotal: 100, discount: 10, shipping: 5 };
  assert.equal(toCsv([order]), 'id,customer,total\n1,"An, Bình",95');
});
