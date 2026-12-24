# Web inspector

Optional and local. It opens its own browser; nothing is added to your application and nothing is uploaded. Needs Node 22.18+.

```bash
cd tools/web-inspector && npm ci && npx playwright install chromium
```

**Record where things are** (repeat after UI changes):

```bash
node src/cli.ts capture --origin http://localhost:4173 --routes /products,/orders \
    --viewports 1440x900,390x844 --out /path/to/project/.nhanviencuatoi/feedback/capture.json
nvc map import --file .nhanviencuatoi/feedback/capture.json      # in the project
```

**Point at a broken element:** `node src/cli.ts pick --origin http://localhost:4173 --routes /products --out feedback.json`. Click the element, describe the problem, save. The click does not reach the page. You get JSON and Markdown.

- Only loopback addresses work unless you pass `--allow-origin`. Add the same origin to `origin_allowlist` in the project config.
- It never reads input values, cookies, storage or request bodies. Errors keep the method, path and status only.
- Element names come from visible text, so a button labelled with a customer's name is recorded. Known patterns such as emails and phone numbers are removed; names of people are not.
- Screenshots need the checkbox. Inputs and `[data-private]` are masked; other text is not.
- Bounds are CSS pixels from the top left of the viewport.
- Pages behind a login are not supported yet: each run starts with an empty session.
- Add `data-testid` or `data-nvc-id` to controls with dynamic labels to give them a stable identity.
