import { join } from 'node:path';
import { runSuite } from '../lib/runner.mjs';
import { ROOT } from '../lib/scripts.mjs';

// Absolute include patterns: c8 only honours them with --allowExternal, and relative ones miss.
runSuite('unit', [join(ROOT, 'tools/stamp-css.mjs'), '{TMP}/**/inline-*.js']);
