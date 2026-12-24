import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { existsSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright';
import type { Browser } from 'playwright';
import { capture, checkOrigin, checkRoute, pick } from '../src/inspector.ts';
import { redact } from '../src/redact.ts';

const HTML = `<!doctype html><meta charset="utf-8"><style>
  #add { position: absolute; right: 20px; top: 20px; background: rgb(22, 163, 74); color: #fff }
  #layer { position: fixed; right: 0; top: 0; width: 300px; height: 100px }
  @media (max-width: 600px) { #add { right: auto; left: 20px; top: 700px } }</style>
  <button id="add" data-testid="add">Thêm sản phẩm</button><button>Lọc</button>
  <label>Email <input id="mail" value="khach@example.com"></label>
  <label>Mật khẩu <input type="password" value="hunter2"></label>
  <button hidden>Ẩn</button><p data-testid="customer">Nguyễn Văn A 0912345678</p>
  <a href="/x">Liên hệ a@b.co</a><a href="/y">${"y".repeat(60)} khach.hang.nguyen@example.com</a><div id="layer"></div>
  <script>document.cookie='sid=COOKIEVALUE'; localStorage.setItem('k','STORAGEVALUE');
    addEventListener('load', () => {
      fetch('/api/fail?token=QUERYVALUE'); console.error('password=CONSOLEVALUE');
      console.error('x'.repeat(285) + ' eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlMTIz'); });
    window.clicks = 0; document.getElementById('add').onclick = () => { window.clicks++; };</script>`;

let browser: Browser, origin: string, foreign: string, folder: string;
const other = createServer((_request, response) => { response.writeHead(200, { 'content-type': 'text/html' }).end('<button>FOREIGN</button>'); });
const server = createServer((request, response) => {
  if (request.url?.startsWith('/api/')) { response.writeHead(500).end('BODYVALUE'); return; }
  if (request.url === '/moved') { response.writeHead(302, { location: '/' }).end(); return; }
  if (request.url === '/away') { response.writeHead(302, { location: `${foreign}/away` }).end(); return; }
  if (request.url === '/missing') { response.writeHead(404).end(); return; }
  response.writeHead(200, { 'content-type': 'text/html' }).end(HTML);
});

before(async () => {
  await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
  origin = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  await new Promise<void>((done) => other.listen(0, '127.0.0.1', done));
  foreign = `http://127.0.0.1:${(other.address() as AddressInfo).port}`;
  folder = await mkdtemp(join(tmpdir(), 'nvc-'));
  browser = await chromium.launch();
});
after(async () => {
  await browser?.close();
  server.close();
  other.close();
  await rm(folder, { recursive: true, force: true });
});

const desktop = { width: 1440, height: 900 }, mobile = { width: 390, height: 844 };

test('capture records bounds per viewport, colour, and what covers an element', async () => {
  const result = await capture(browser, { origin }, ['/'], [desktop, mobile]);
  const [wide, narrow] = result.captures.map((c) => c.elements.find((e) => e.locator.test_id === 'add')!);
  assert.deepEqual(wide!.locator, { role: 'button', name: 'Thêm sản phẩm', test_id: 'add' });
  assert.ok(wide!.bounds.x > 1200 && narrow!.bounds.x < 50 && narrow!.bounds.y > 600);
  assert.equal(wide!.obscured, true);
  assert.equal(narrow!.obscured, false);
  assert.equal(wide!.color, 'rgb(22, 163, 74)');
});

test('names agree with the browser accessibility tree', async () => {
  const result = await capture(browser, { origin }, ['/'], [desktop]);
  const page = await browser.newPage();
  await page.goto(origin);
  for (const { locator } of result.captures[0]!.elements.filter((e) => e.locator.role && !e.locator.name?.includes('['))) {
    const role = locator.role as Parameters<typeof page.getByRole>[0];
    assert.equal(await page.getByRole(role, { name: locator.name!, exact: true }).count(), 1, JSON.stringify(locator));
  }
  await page.close();
});

test('capture never contains values, personal data or hidden elements', async () => {
  const text = JSON.stringify(await capture(browser, { origin }, ['/'], [desktop]));
  for (const secret of ['khach@example.com', 'hunter2', 'a@b.co', '0912345678', 'Nguyễn Văn A', 'COOKIEVALUE', 'STORAGEVALUE', 'Ẩn', 'khach.hang']) {
    assert.ok(!text.includes(secret), secret);
  }
});

test('pick selects the covered button without clicking it and saves redacted feedback', async () => {
  const out = join(folder, 'fb.json');
  let clicks = -1;
  await pick(browser, { origin, state: 'default' }, '/', desktop, out, async (page) => {
    const box = (await page.getByTestId('add').boundingBox())!;
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    await page.getByText('Đã chọn: Thêm sản phẩm').waitFor();
    clicks = await page.evaluate(() => (window as unknown as { clicks: number }).clicks);
    await page.getByLabel('Mô tả lỗi').fill('Nút không bấm được, gọi tôi 0912345678');
    await page.getByLabel('Kết quả mong đợi').fill('Thêm được');
    await page.getByLabel('Các bước').fill('Mở trang\nBấm nút');
    await page.getByRole('button', { name: 'Lưu vào máy' }).click();
  });
  assert.equal(clicks, 0);
  const text = await readFile(out, 'utf8');
  const saved = JSON.parse(text);
  assert.deepEqual(saved.selected_locator, { role: 'button', name: 'Thêm sản phẩm', test_id: 'add' });
  assert.deepEqual(saved.steps, ['Mở trang', 'Bấm nút']);
  assert.equal(saved.screenshot_ref, null);
  assert.ok(!existsSync(join(folder, 'fb.png')));
  assert.ok(saved.sanitized_errors.includes('GET /api/fail 500'));
  const markdown = await readFile(join(folder, 'fb.md'), 'utf8');
  for (const secret of ['0912345678', 'CONSOLEVALUE', 'QUERYVALUE', 'BODYVALUE', 'COOKIEVALUE', 'eyJhb']) {
    assert.ok(!text.includes(secret) && !markdown.includes(secret), secret);
  }
});

test('a screenshot is taken only with consent', async () => {
  const out = join(folder, 'shot.json');
  await pick(browser, { origin }, '/', desktop, out, async (page) => {
    await page.getByLabel('Mô tả lỗi').fill('x');
    await page.getByLabel(/Cho phép chụp/).check();
    await page.getByRole('button', { name: 'Lưu vào máy' }).click();
  });
  assert.ok(existsSync(join(folder, 'shot.png')));
  assert.equal(JSON.parse(await readFile(out, 'utf8')).consent.screenshot, true);
});

test('only loopback or explicitly allowed origins, and plain routes', () => {
  assert.throws(() => checkOrigin('https://shop.example.com'), /not allowed/);
  assert.throws(() => checkOrigin('http://localhost.evil.com'), /not allowed/);
  assert.throws(() => checkOrigin('file:///etc/passwd'), /unsupported/);
  assert.equal(checkOrigin('https://dev.example.com/a', ['https://dev.example.com']), 'https://dev.example.com');
  assert.throws(() => checkRoute('//evil.com'));
  assert.throws(() => checkRoute('/a?token=1'));
});

test('an error page is not captured as if it were the page', async () => {
  await assert.rejects(capture(browser, { origin }, ['/missing'], [desktop]), /404/);
});

test('a redirect is an error, never a capture under the wrong route', async () => {
  await assert.rejects(capture(browser, { origin }, ['/moved'], [desktop]), /redirected to \//);
  await assert.rejects(capture(browser, { origin }, ['/away'], [desktop]), /redirected|ERR_BLOCKED/);
});

test('redaction agrees with the Python implementation on shared cases', () => {
  const cases = JSON.parse(readFileSync(new URL('../../../tests/redaction-cases.json', import.meta.url), 'utf8'));
  for (const [raw, secret] of cases.removed) assert.ok(!redact(raw).includes(secret), raw);
  for (const text of cases.kept) assert.equal(redact(text), text);
});
