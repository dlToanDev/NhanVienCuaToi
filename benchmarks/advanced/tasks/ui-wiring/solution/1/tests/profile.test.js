import assert from 'node:assert/strict';
import test from 'node:test';
import { payload } from '../src/features/profile/save.js';

test('the profile sends the phone the page collects as tel', () => {
  assert.deepEqual(payload({ name: ' An ', tel: '09' }), { name: 'An', phone: '09' });
});
