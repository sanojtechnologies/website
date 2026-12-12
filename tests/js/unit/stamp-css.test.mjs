import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { ROOT, scratchDir } from '../lib/scripts.mjs';
import { stampCss } from '../../../tools/stamp-css.mjs';

const A = '/* Hallmark · one */';
const B = '/* Hallmark · two\n * second line */';

test('copies the stamp blocks before @font-face to the top of the css', () => {
  const src = `${A}\n${B}\n@font-face{}\n/* Hallmark · late */\n`;
  assert.equal(stampCss(src, 'a{b:c}'), `${A}\n${B}\na{b:c}`);
});

test('leaves the css alone when the source has no stamp', () => {
  assert.equal(stampCss('@font-face{}', 'a{b:c}'), 'a{b:c}');
});

test('replaces an existing stamp so the result is idempotent', () => {
  const src = `${A}\n@font-face{}`;
  const once = stampCss(src, 'a{}');
  assert.equal(stampCss(src, once), once);
  assert.equal(stampCss(src, '/* Hallmark · old */\n/* Hallmark · older */\na{}'), `${A}\na{}`);
});

test('the CLI stamps styles.css in the working directory', () => {
  const cwd = scratchDir('stamp-cli');
  mkdirSync(join(cwd, 'src'), { recursive: true });
  writeFileSync(join(cwd, 'src/input.css'), `${A}\n@font-face{}`);
  writeFileSync(join(cwd, 'styles.css'), 'a{}');
  const r = spawnSync(process.execPath, [join(ROOT, 'tools/stamp-css.mjs')], { cwd, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.equal(readFileSync(join(cwd, 'styles.css'), 'utf8'), `${A}\na{}`);
});

test('the real source stamps the real styles.css to itself (byte-identical)', () => {
  const src = readFileSync(join(ROOT, 'src/input.css'), 'utf8');
  const css = readFileSync(join(ROOT, 'styles.css'), 'utf8');
  assert.equal(stampCss(src, css), css);
});
