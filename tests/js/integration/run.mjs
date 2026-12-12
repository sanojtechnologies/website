import { join } from 'node:path';
import { runSuite } from '../lib/runner.mjs';
import { ROOT } from '../lib/scripts.mjs';

// c8 gates the Node code (stamp-css run as a subprocess); the Chrome inline-script gate lives in site.test.mjs.
runSuite('integration', [join(ROOT, 'tools/stamp-css.mjs')]);
