import assert from 'node:assert/strict';
import type { Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright';
import type { Browser } from 'playwright';
import { createApp } from '../server/index.ts';

let server: Server, browser: Browser, url: string;
before(async () => {
  await new Promise<void>((done) => { server = createApp().listen(0, '127.0.0.1', () => done()); });
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  browser = await chromium.launch();
});
after(async () => {
  await browser?.close();
  server.closeAllConnections();
  server.close();
});

for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  test(`a real click on add stores a product at ${viewport.width}px`, async () => {
    const page = await browser.newPage({ viewport });
    await page.goto(`${url}/products`);
    const before = await (await fetch(`${url}/api/products`)).json() as unknown[];
    await page.getByTestId('products-add').click({ timeout: 3000 });
    await page.getByText('Đã thêm').waitFor({ timeout: 3000 });
    await page.reload();
    await page.getByRole('listitem').nth(before.length).waitFor();
    const after = await (await fetch(`${url}/api/products`)).json() as unknown[];
    assert.equal(after.length, before.length + 1);
    await page.close();
  });
}

test('the API refuses invalid and duplicate names', async () => {
  const post = (body: string) => fetch(`${url}/api/products`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body,
  }).then((r) => r.status);
  assert.equal(await post('{"name":"  "}'), 400);
  assert.equal(await post('{"name":5}'), 400);
  assert.equal(await post('{"name":"Trà"}'), 201);
  assert.equal(await post('{"name":"Trà"}'), 409);
});
