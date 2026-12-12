// Runs the real tools/stamp-css.mjs as a CLI subprocess against temp copies of the real inputs.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { ROOT, scratchDir } from '../lib/scripts.mjs';

const SCRIPT = join(ROOT, 'tools/stamp-css.mjs');

function tree(name, input, styles) {
  const cwd = scratchDir(name);
  mkdirSync(join(cwd, 'src'), { recursive: true });
  writeFileSync(join(cwd, 'src/input.css'), input);
  writeFileSync(join(cwd, 'styles.css'), styles);
  return cwd;
}

function run(cwd) {
  const r = spawnSync(process.execPath, [SCRIPT], { cwd, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  return readFileSync(join(cwd, 'styles.css'), 'utf8');
}

const realInput = readFileSync(join(ROOT, 'src/input.css'), 'utf8');
const realStyles = readFileSync(join(ROOT, 'styles.css'), 'utf8');

test('on a copy of the real inputs the CLI leaves styles.css byte-identical', () => {
  assert.equal(run(tree('real', realInput, realStyles)), realStyles);
});

test('the CLI re-stamps a stripped styles.css to the real one', () => {
  const stripped = realStyles.replace(/^(\/\*\s*Hallmark[\s\S]*?\*\/\n)+/, '');
  assert.notEqual(stripped, realStyles);
  assert.equal(run(tree('stripped', realInput, stripped)), realStyles);
});

test('the CLI ignores Hallmark comments that come after @font-face', () => {
  const input = `/* Hallmark · head */\n@font-face{}\n/* Hallmark · late */\n`;
  assert.equal(run(tree('late', input, 'a{}')), '/* Hallmark · head */\na{}');
});

test('the CLI leaves styles.css alone when the source has no stamp', () => {
  assert.equal(run(tree('nostamp', '@font-face{}', 'a{}')), 'a{}');
});
