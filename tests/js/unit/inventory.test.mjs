import assert from 'node:assert/strict';
import test from 'node:test';
import { ALL_PAGES, JS_FILES, SCRIPT_PAGES, inlineScripts, inventory, readPage } from '../lib/scripts.mjs';

// Coverage only counts files a test loads. If this fails, add tests for the new file and list it in lib/scripts.mjs.
test('every page and script in the repository is covered by this suite', () => {
  const { pages, js } = inventory();
  assert.deepEqual(pages, [...ALL_PAGES].sort());
  assert.deepEqual(js, [...JS_FILES].sort());
  for (const page of pages) assert.equal(inlineScripts(readPage(page)).length, SCRIPT_PAGES[page] ?? 0, page);
});
