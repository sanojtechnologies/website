// Copy the Hallmark stamp block from src/input.css to the top of the minified styles.css.
// Minification strips comments, and Hallmark's linter reads the stamp from the first lines of the CSS a page loads.
import { readFileSync, writeFileSync } from 'node:fs';

const src = readFileSync('src/input.css', 'utf8');
const stamp = [];
for (const m of src.matchAll(/\/\*\s*Hallmark[\s\S]*?\*\//g)) {
  if (m.index > src.indexOf('@font-face')) break;
  stamp.push(m[0]);
}
const out = readFileSync('styles.css', 'utf8').replace(/^(\/\*\s*Hallmark[\s\S]*?\*\/\n)+/, '');
writeFileSync('styles.css', stamp.length ? stamp.join('\n') + '\n' + out : out);
