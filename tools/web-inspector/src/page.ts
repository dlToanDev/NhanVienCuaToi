// These functions run inside the page. They must be self-contained, and they never read
// input values, cookies, storage or request bodies.

export interface Locator { role?: string; name?: string; test_id?: string }
export interface Bounds { x: number; y: number; width: number; height: number }
export interface Described {
  tag: string; locator: Locator; nvc_id?: string; bounds: Bounds;
  visible: boolean; enabled: boolean; obscured?: boolean; color?: string;
}
export interface Draft {
  element: Described | null; description: string; expected: string; actual: string;
  steps: string[]; screenshot: boolean;
}

export function installHelpers(): void {
  const interactive = 'button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=link],[role=tab],[role=menuitem]';
  const inputRoles: Record<string, string> = {
    checkbox: 'checkbox', radio: 'radio', submit: 'button', button: 'button', reset: 'button',
    range: 'slider', number: 'spinbutton', search: 'searchbox',
  };
  const clean = (text: string | null | undefined) => (text ?? '').replace(/\s+/g, ' ').trim().slice(0, 5000);

  function role(el: Element): string | undefined {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit;
    if (el instanceof HTMLInputElement) return inputRoles[el.type] ?? 'textbox';
    return { BUTTON: 'button', A: 'link', SELECT: 'combobox', TEXTAREA: 'textbox' }[el.tagName];
  }

  function name(el: Element): string {
    const ids = el.getAttribute('aria-labelledby');
    if (ids) return clean(ids.split(/\s+/).map((id) => document.getElementById(id)?.textContent ?? '').join(' '));
    const direct = el.getAttribute('aria-label');
    if (direct) return clean(direct);
    const field = el instanceof HTMLInputElement || el instanceof HTMLSelectElement || el instanceof HTMLTextAreaElement;
    if (field) {
      const label = el.labels?.[0];
      if (label) {
        const copy = label.cloneNode(true) as Element;
        copy.querySelectorAll('input,select,textarea').forEach((n) => n.remove());
        return clean(copy.textContent);
      }
      return clean(el.getAttribute('placeholder') ?? el.getAttribute('title'));
    }
    if (!el.matches(interactive)) return '';
    return clean(el.textContent) || clean(el.querySelector('img[alt]')?.getAttribute('alt') ?? el.getAttribute('title'));
  }

  function describe(el: Element): Described {
    const box = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    const visible = box.width > 0 && box.height > 0 && style.visibility === 'visible' && style.opacity !== '0';
    const x = box.x + box.width / 2, y = box.y + box.height / 2;
    const locator: Locator = {};
    const r = role(el), n = name(el), t = el.getAttribute('data-testid'), id = el.getAttribute('data-nvc-id');
    if (r) locator.role = r;
    if (n) locator.name = n;
    if (t) locator.test_id = t;
    const result: Described = {
      tag: el.tagName.toLowerCase(), locator, visible,
      enabled: !el.matches(':disabled') && el.getAttribute('aria-disabled') !== 'true',
      bounds: { x: Math.round(box.x), y: Math.round(box.y), width: Math.round(box.width), height: Math.round(box.height) },
      color: /, 0\)$|^transparent$/.test(style.backgroundColor) ? style.color : style.backgroundColor,
    };
    if (id) result.nvc_id = id;
    if (visible && x >= 0 && y >= 0 && x < innerWidth && y < innerHeight) {
      const top = document.elementFromPoint(x, y);
      result.obscured = !(top && (el.contains(top) || top.contains(el) && !!top.closest('label')));
    }
    return result;
  }

  const target = (el: Element) => el.closest(`${interactive},[data-testid],[data-nvc-id]`) ?? el;
  const all = () => [...document.querySelectorAll(`${interactive},[data-testid],[data-nvc-id]`)]
    .map(describe).filter((d) => d.visible);
  Object.assign(window, { __nvc: { describe, target, all } });
}

export interface Helpers {
  describe(el: Element): Described; target(el: Element): Element; all(): Described[];
}

export function installOverlay(): void {
  const { describe, target } = (window as unknown as { __nvc: Helpers }).__nvc;
  const host = document.createElement('div');
  host.id = 'nvc-inspector';
  const root = host.attachShadow({ mode: 'open' });
  root.innerHTML = `
    <style>
      :host { all: initial; }
      .frame { position: fixed; border: 2px solid #2563eb; background: #2563eb22; pointer-events: none; z-index: 2147483646; }
      form { position: fixed; left: 12px; bottom: 12px; width: min(340px, calc(100vw - 24px)); box-sizing: border-box;
        background: #fff; color: #111; border: 1px solid #999; border-radius: 6px; padding: 12px; z-index: 2147483647;
        font: 14px/1.4 system-ui, sans-serif; }
      label { display: block; margin-top: 8px; }
      textarea { width: 100%; box-sizing: border-box; font: inherit; }
      button { margin-top: 10px; padding: 6px 12px; font: inherit; }
    </style>
    <div class="frame" hidden></div>
    <form aria-label="Gửi góp ý">
      <strong id="picked">Bấm vào phần tử bị lỗi trên trang</strong>
      <label>Mô tả lỗi<textarea name="description" rows="2" required></textarea></label>
      <label>Kết quả mong đợi<textarea name="expected" rows="1"></textarea></label>
      <label>Kết quả thực tế<textarea name="actual" rows="1"></textarea></label>
      <label>Các bước, mỗi dòng một bước<textarea name="steps" rows="2"></textarea></label>
      <label><input type="checkbox" name="screenshot"> Cho phép chụp màn hình (ô nhập liệu được che)</label>
      <button type="submit">Lưu vào máy</button>
      <button type="button" id="again">Chọn lại</button>
    </form>`;
  document.documentElement.append(host);
  const frame = root.querySelector<HTMLElement>('.frame')!;
  const form = root.querySelector('form')!;
  const picked = root.querySelector('#picked')!;
  let selected: Described | null = null;

  const own = (event: Event) => event.composedPath().includes(host);
  // The visible layer may hide the element the user means, so look through everything at the point.
  const at = (event: MouseEvent) => {
    const stack = document.elementsFromPoint(event.clientX, event.clientY).filter((el) => el !== host);
    const hit = stack.map(target).find((el) => el.matches('button,a[href],input,select,textarea,[role],[data-testid],[data-nvc-id]'));
    return hit ?? stack[0] ?? document.body;
  };
  const outline = (el: Element) => {
    const box = el.getBoundingClientRect();
    frame.hidden = false;
    Object.assign(frame.style, { left: `${box.x}px`, top: `${box.y}px`, width: `${box.width}px`, height: `${box.height}px` });
  };
  addEventListener('mousemove', (event) => { if (!selected && !own(event)) outline(at(event)); }, true);
  for (const type of ['pointerdown', 'mousedown', 'mouseup', 'pointerup', 'click'] as const) {
    addEventListener(type, (event) => {
      if (own(event) || selected) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      if (type !== 'click') return;
      const el = at(event as MouseEvent);
      selected = describe(el);
      outline(el);
      picked.textContent = `Đã chọn: ${(selected.locator.name ?? selected.locator.test_id ?? selected.tag).slice(0, 80)}`;
    }, true);
  }
  root.querySelector('#again')!.addEventListener('click', () => {
    selected = null;
    frame.hidden = true;
    picked.textContent = 'Bấm vào phần tử bị lỗi trên trang';
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const data = new FormData(form);
    const text = (key: string) => String(data.get(key) ?? '').trim();
    const draft: Draft = {
      element: selected, description: text('description'), expected: text('expected'), actual: text('actual'),
      steps: text('steps').split('\n').map((s) => s.trim()).filter(Boolean), screenshot: data.has('screenshot'),
    };
    void (window as unknown as { nvcSave(d: Draft): Promise<void> }).nvcSave(draft)
      .then(() => { picked.textContent = 'Đã lưu.'; }, () => { picked.textContent = 'Không lưu được.'; });
  });
}
