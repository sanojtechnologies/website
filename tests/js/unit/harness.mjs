// jsdom harness: load a real page, then run its real inline scripts inside the window.
// Each script's exact text is written to a temp file and run with vm.Script under that file:// name,
// so V8 (and therefore c8) attributes coverage to the shipped code, not to a copy in the test.
import { Script } from 'node:vm';
import { JSDOM } from 'jsdom';
import { inlineScripts, materialise, readPage, scratchDir } from '../lib/scripts.mjs';

const dir = scratchDir('unit-scripts');

export async function loadPage(rel, { before } = {}) {
  const html = readPage(rel);
  const dom = new JSDOM(html, { url: `https://sanojtechnology.com/${rel}`, runScripts: 'outside-only' });
  const { window } = dom;
  await new Promise((resolve) => window.addEventListener('load', resolve));
  const timers = [];
  window.setTimeout = (fn, ms) => timers.push({ fn, ms });
  if (before) before(window);
  const context = dom.getInternalVMContext();
  for (const s of inlineScripts(html)) {
    new Script(s.text, { filename: materialise(dir, s.text) }).runInContext(context);
  }
  return { dom, window, document: window.document, timers };
}

export function click(window, el) {
  const ev = new window.MouseEvent('click', { bubbles: true, cancelable: true });
  el.dispatchEvent(ev);
  return ev;
}

export function ready(window) {
  window.document.dispatchEvent(new window.Event('DOMContentLoaded'));
}

export function setNavigator(window, props) {
  for (const [k, v] of Object.entries(props)) {
    Object.defineProperty(window.navigator, k, { value: v, configurable: true });
  }
}
