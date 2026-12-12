// Copy the Hallmark stamp block from src/input.css to the top of the minified styles.css.
// Minification strips comments, and Hallmark's linter reads the stamp from the first lines of the CSS a page loads.
import { readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export function stampCss(src, css) {
  const stamp = [];
  for (const m of src.matchAll(/\/\*\s*Hallmark[\s\S]*?\*\//g)) {
    if (m.index > src.indexOf('@font-face')) break;
    stamp.push(m[0]);
  }
  const out = css.replace(/^(\/\*\s*Hallmark[\s\S]*?\*\/\n)+/, '');
  return stamp.length ? stamp.join('\n') + '\n' + out : out;
}

// Run only when executed directly (node tools/stamp-css.mjs), not when imported.
if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const src = readFileSync('src/input.css', 'utf8');
  const css = readFileSync('styles.css', 'utf8');
  writeFileSync('styles.css', stampCss(src, css));
}
