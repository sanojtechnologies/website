// Integration plumbing: Chrome discovery, an in-test static server for the real repo,
// hermetic request handling, and Chrome-native JS coverage for the pages' inline scripts.
import { existsSync, readFileSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, sep } from 'node:path';
import puppeteer from 'puppeteer-core';
import { ROOT, SCRIPT_PAGES, inlineScripts, readPage } from '../lib/scripts.mjs';

const CANDIDATES = [
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/google-chrome-stable',
  '/opt/google/chrome/chrome',
];

export function findChrome() {
  const tried = [];
  for (const p of [process.env.CHROME_PATH, ...CANDIDATES]) {
    if (!p) continue;
    tried.push(p);
    if (existsSync(p)) return p;
  }
  throw new Error(
    'Google Chrome not found, so the integration tests cannot run (they never skip). ' +
      `Set CHROME_PATH to a Chrome/Chromium binary. Looked at: ${tried.join(', ') || '(nothing)'}`,
  );
}

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif', '.woff2': 'font/woff2', '.ico': 'image/x-icon',
  '.txt': 'text/plain', '.xml': 'application/xml',
};

// Serves the repo like GitHub Pages: directories map to index.html, unknown paths get 404.html with status 404.
export async function startServer() {
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    let file = normalize(join(ROOT, path));
    let status = 200;
    const inside = file === ROOT || file.startsWith(ROOT + sep);
    if (inside && existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
    if (!inside || !existsSync(file) || file.split(sep).includes('node_modules')) {
      file = join(ROOT, '404.html');
      status = 404;
    }
    res.writeHead(status, { 'content-type': TYPES[extname(file)] || 'application/octet-stream' });
    res.end(readFileSync(file));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  return { origin, close: () => new Promise((resolve) => server.close(resolve)) };
}

// 1x1 transparent PNG for stubbed images.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMAASsJTYQAAAAASUVORK5CYII=', 'base64');

const STUBBED_HOSTS = new Set([
  'static.cloudflareinsights.com', 'i.ytimg.com', 'www.youtube-nocookie.com', 'www.youtube.com', 'play.google.com',
]);

const INLINE = Object.keys(SCRIPT_PAGES).flatMap((page) =>
  inlineScripts(readPage(page)).map((s, i) => ({ key: `${page}#${i}`, page, ...s })),
);
const covered = new Map(INLINE.map((s) => [s.key, new Uint8Array(s.text.length)]));

export const externalRequests = [];

export async function launch() {
  return puppeteer.launch({
    executablePath: findChrome(),
    headless: true,
    args: ['--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage'],
  });
}

// Open a page with hermetic networking, error capture and JS coverage. `init` runs before any page script.
export async function openPage(browser, origin, rel, { width = 1280, height = 900, init, guardClicks = false } = {}) {
  const page = await browser.newPage();
  await page.setViewport({ width, height });
  const problems = { console: [], pageErrors: [], failedRequests: [], badResponses: [] };
  page.on('console', (m) => { if (m.type() === 'error') problems.console.push(m.text()); });
  page.on('pageerror', (e) => problems.pageErrors.push(String(e)));
  page.on('requestfailed', (r) => {
    if (r.url().startsWith(origin)) problems.failedRequests.push(`${r.url()} ${r.failure()?.errorText}`);
  });
  page.on('response', (r) => {
    if (r.url().startsWith(origin) && r.status() >= 400) problems.badResponses.push(`${r.url()} ${r.status()}`);
  });
  const seen = [];
  await page.setRequestInterception(true);
  page.on('request', (req) => {
    const url = new URL(req.url());
    if (req.url().startsWith(origin)) return req.continue();
    seen.push(req.url());
    if (!STUBBED_HOSTS.has(url.hostname)) {
      externalRequests.push(req.url());
      return req.abort('blockedbyclient');
    }
    const headers = { 'access-control-allow-origin': '*' }; // module scripts are fetched in CORS mode
    if (req.resourceType() === 'image') return req.respond({ status: 200, headers, contentType: 'image/png', body: PNG });
    if (req.resourceType() === 'document') return req.respond({ status: 200, headers, contentType: 'text/html', body: '<!doctype html><title>stub</title>' });
    return req.respond({ status: 200, headers, contentType: 'text/javascript', body: '' });
  });
  if (guardClicks) {
    // Keep the browser on the page when a test clicks a real link (wa.me, Play, in-page anchors).
    await page.evaluateOnNewDocument(() => {
      addEventListener('click', (e) => { if (e.target.closest && e.target.closest('a')) e.preventDefault(); }, true);
    });
  }
  if (init) await page.evaluateOnNewDocument(init); // function or source string
  await page.coverage.startJSCoverage({ resetOnNavigation: false, reportAnonymousScripts: true });
  const response = await page.goto(`${origin}/${rel}`, { waitUntil: 'load' });
  return {
    page, problems, seen, response,
    async close() {
      recordFor(rel, await page.coverage.stopJSCoverage());
      await page.close();
    },
  };
}

// Fold Chrome's covered byte ranges into the bitmaps of the page that was loaded, matching scripts by exact source text.
// Each page is credited only for what ran on that page, even where the kits share identical script text.
function recordFor(rel, entries) {
  for (const entry of entries) {
    for (const s of INLINE) {
      if (s.page !== rel || s.text !== entry.text) continue;
      for (const r of entry.ranges) covered.get(s.key).fill(1, r.start, r.end);
    }
  }
}

export function coverageReport() {
  const rows = [];
  let total = 0;
  let hit = 0;
  for (const s of INLINE) {
    const bits = covered.get(s.key);
    const n = bits.reduce((a, b) => a + b, 0);
    total += bits.length;
    hit += n;
    const missing = [];
    for (let i = 0; i < bits.length; ) {
      if (bits[i]) { i++; continue; }
      let j = i;
      while (j < bits.length && !bits[j]) j++;
      const line = readPage(s.page).slice(0, s.start + i).split('\n').length;
      missing.push(`line ${line}: ${JSON.stringify(s.text.slice(i, Math.min(j, i + 60)))}`);
      i = j;
    }
    rows.push({ key: s.key, bytes: bits.length, covered: n, missing });
  }
  return { rows, total, hit };
}
