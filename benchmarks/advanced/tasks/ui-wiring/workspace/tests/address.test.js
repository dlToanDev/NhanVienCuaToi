import assert from 'node:assert/strict';
import test from 'node:test';
import { payload } from '../src/features/address/save.js';

test('the address keeps its phone', () => {
  assert.deepEqual(payload({ street: ' A ', phone: '09' }), { street: 'A', phone: '09' });
});
