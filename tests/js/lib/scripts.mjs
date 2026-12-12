// Shared helpers: locate the repo's pages and pull their first-party inline <script> blocks out of the real HTML.
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export const ROOT = resolve(dirname(new URL(import.meta.url).pathname), '..', '..', '..');

export const KITS = ['daily-clear', 'minutely', 'offline-compressor', 'sortlock', 'storm-cloud', 'tilt-push'].map(
  (a) => `${a}/press/index.html`,
);

// Every page that carries first-party inline JavaScript, with the number of such blocks it should have.
export const SCRIPT_PAGES = {
  'index.html': 2,
  'privacy.html': 1,
  'card/manoj/index.html': 1,
  'card/sahitya/index.html': 1,
  'press/index.html': 1,
  ...Object.fromEntries(KITS.map((k) => [k, 1])),
};

// Every page the smoke tests visit (404.html has no script).
export const ALL_PAGES = [...Object.keys(SCRIPT_PAGES), '404.html'];

// First-party JavaScript files the suites measure. tailwind.config.js is build configuration, not code.
export const JS_FILES = ['tools/stamp-css.mjs'];
const NOT_MEASURED = ['tailwind.config.js'];

// What is really in the repository, so a new page or script cannot escape the coverage gates unnoticed.
export function inventory() {
  const files = readdirSync(ROOT, { withFileTypes: true })
    .filter((d) => !d.name.startsWith('.') && !['node_modules', 'tests'].includes(d.name))
    .flatMap((d) => (d.isDirectory() ? readdirSync(join(ROOT, d.name), { recursive: true }).map((f) => `${d.name}/${f}`) : [d.name]));
  return {
    pages: files.filter((f) => f.endsWith('.html')).sort(),
    js: files.filter((f) => /\.[cm]?js$/.test(f) && !NOT_MEASURED.includes(f)).sort(),
  };
}

export function readPage(rel) {
  return readFileSync(join(ROOT, rel), 'utf8');
}

// Inline, non-JSON-LD script blocks with their byte-accurate offsets into the page source.
export function inlineScripts(html) {
  const found = [];
  for (const m of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)) {
    if (/\bsrc\s*=/.test(m[1]) || /application\/ld\+json/.test(m[1])) continue;
    const start = m.index + m[0].indexOf('>') + 1;
    found.push({ text: m[2], start, end: start + m[2].length });
  }
  return found;
}

// A scratch directory under the OS temp dir (never inside the repo). Honours SANOJ_JS_TMP so a runner can own cleanup.
export function scratchDir(name) {
  const base = process.env.SANOJ_JS_TMP || mkdtempSync(join(tmpdir(), 'sanoj-js-'));
  const dir = join(base, name);
  mkdirSync(dir, { recursive: true });
  return dir;
}

// Write a script's exact text to a content-addressed file and return its file:// URL, so V8 coverage can be attributed to it.
export function materialise(dir, text) {
  const hash = createHash('sha1').update(text).digest('hex').slice(0, 12);
  const file = join(dir, `inline-${hash}.js`);
  writeFileSync(file, text);
  return pathToFileURL(file).href;
}
