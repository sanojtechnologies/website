// Run a node:test suite under c8 with 100% line/branch/function/statement gates; all scratch and coverage data live in the OS temp dir.
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { ROOT } from './scripts.mjs';

export function runSuite(name, include) {
  const tmp = mkdtempSync(join(tmpdir(), `sanoj-js-${name}-`));
  const args = [
    join(ROOT, 'node_modules', 'c8', 'bin', 'c8.js'),
    '--temp-directory', join(tmp, 'v8'),
    '--reports-dir', join(tmp, 'report'),
    '--reporter', 'text',
    '--all=false',
    '--allowExternal',
    '--check-coverage', '--lines=100', '--branches=100', '--functions=100', '--statements=100',
    ...include.flatMap((p) => ['--include', p.replace('{TMP}', tmp)]),
    process.execPath, '--test', '--test-concurrency=1', join(ROOT, 'tests', 'js', name, '*.test.mjs'),
  ];
  const r = spawnSync(process.execPath, args, {
    cwd: ROOT,
    stdio: 'inherit',
    env: { ...process.env, SANOJ_JS_TMP: tmp },
  });
  rmSync(tmp, { recursive: true, force: true });
  process.exit(r.status ?? 1);
}
