import { readFileSync } from 'node:fs';

interface Rule { name: string; flags: string; pattern: string; replacement: string }

const file = new URL('../../../schemas/redaction.json', import.meta.url);
const rules = (JSON.parse(readFileSync(file, 'utf8')) as { rules: Rule[] }).rules.map((r) => ({
  name: r.name,
  pattern: new RegExp(r.pattern, `g${r.flags}`),
  replacement: r.replacement.replace(/\\(\d)/g, '$$$1'),
}));

export type Counts = Record<string, number>;

export function redact(text: string, counts: Counts = {}): string {
  text = text.normalize('NFC');
  for (const { name, pattern, replacement } of rules) {
    const hits = text.match(pattern)?.length ?? 0;
    if (hits) {
      counts[name] = (counts[name] ?? 0) + hits;
      text = text.replace(pattern, replacement);
    }
  }
  return text;
}
