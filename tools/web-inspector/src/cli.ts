#!/usr/bin/env node
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';
import { capture, checkOrigin, checkRoute, pick } from './inspector.ts';
import type { Size, Target } from './inspector.ts';

const HELP = `nvc-inspect: local web inspector. Nothing is uploaded.

  nvc-inspect capture --origin http://localhost:4173 --routes /products,/orders \\
      --viewports 1440x900,390x844 --out capture.json      then: nvc map import --file capture.json
  nvc-inspect pick --origin http://localhost:4173 --routes /products --viewports 1440x900 \\
      --out feedback.json                                  then: nvc feedback resolve --file feedback.json

Options: --state NAME  --theme light|dark  --revision SHA  --allow-origin URL (repeatable)
         --headed (capture)  --channel chrome (use an installed browser)`;

function size(text: string): Size {
  const match = /^(\d{2,5})x(\d{2,5})$/.exec(text);
  if (!match) throw new Error(`viewport must look like 1440x900: ${text}`);
  return { width: Number(match[1]), height: Number(match[2]) };
}

async function main(): Promise<void> {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      origin: { type: 'string' }, routes: { type: 'string', default: '/' }, out: { type: 'string' },
      viewports: { type: 'string', default: '1440x900' }, state: { type: 'string' }, theme: { type: 'string' },
      revision: { type: 'string' }, 'allow-origin': { type: 'string', multiple: true }, channel: { type: 'string' },
      headed: { type: 'boolean', default: false }, help: { type: 'boolean', short: 'h', default: false },
    },
  });
  const command = positionals[0];
  if (values.help || !command) { console.log(HELP); return; }
  if (command !== 'capture' && command !== 'pick') throw new Error(`unknown command: ${command}`);
  if (!values.origin || !values.out) throw new Error('--origin and --out are required');
  if (values.theme && values.theme !== 'light' && values.theme !== 'dark') throw new Error('--theme is light or dark');

  const target: Target = { origin: values.origin, allow: values['allow-origin'] ?? [] };
  if (values.state) target.state = values.state;
  if (values.theme) target.theme = values.theme as 'light' | 'dark';
  if (values.revision) target.revision = values.revision;
  checkOrigin(target.origin, target.allow);
  const routes = values.routes.split(',').map(checkRoute);
  const sizes = values.viewports.split(',').map(size);

  const browser = await chromium.launch({
    headless: command === 'capture' && !values.headed, ...(values.channel && { channel: values.channel }),
  });
  try {
    if (command === 'capture') {
      const result = await capture(browser, target, routes, sizes);
      await mkdir(dirname(values.out), { recursive: true });
      await writeFile(values.out, `${JSON.stringify(result, null, 1)}\n`);
      console.log(`${result.captures.length} captures → ${values.out}`);
    } else {
      console.log(`saved ${await pick(browser, target, routes[0]!, sizes[0]!, values.out)}`);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error: unknown) => {
  console.error(`nvc-inspect: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 2;
});
