// Drives the real site in real headless Chrome. Every inline script's Chrome-native block coverage is measured
// across all the tests below and the final test fails unless each script is 100% covered.
//
// Paths a visitor's browser never takes as shipped are reached by stubbing browser APIs before the page's own
// scripts run (evaluateOnNewDocument): no analytics token, no navigator.share / clipboard, no
// IntersectionObserver, trackers that throw. The page source itself is always served unmodified.
import assert from 'node:assert/strict';
import test, { after, before, describe } from 'node:test';
import { ALL_PAGES, KITS, SCRIPT_PAGES } from '../lib/scripts.mjs';
import { coverageReport, externalRequests, launch, openPage, startServer } from './chrome.mjs';

const TOKEN = '54eec4ca55f14407903cc0e5da73ca10';
const BEACON = 'https://static.cloudflareinsights.com/beacon.min.js';
const CARDS = ['card/manoj/index.html', 'card/sahitya/index.html'];
const MOBILE = { width: 375, height: 812 };

let browser;
let server;
before(async () => {
  browser = await launch();
  server = await startServer();
});
after(async () => {
  await browser?.close();
  await server?.close();
});

// Open a page, run `fn`, always close it (which banks its coverage), and return fn's result.
async function withPage(rel, opts, fn) {
  const p = await openPage(browser, server.origin, rel, { guardClicks: true, ...opts });
  try {
    return await fn(p);
  } finally {
    await p.close();
  }
}

const clean = (p) => {
  assert.deepEqual(p.problems, { console: [], pageErrors: [], failedRequests: [], badResponses: [] });
};

describe('smoke: every page loads cleanly at desktop and mobile widths', () => {
  for (const [label, size] of [['1280px', { width: 1280, height: 900 }], ['375px', MOBILE]]) {
    for (const rel of ALL_PAGES) {
      test(`${rel} @ ${label}`, async () => {
        await withPage(rel, size, async (p) => {
          assert.equal(p.response.status(), 200);
          clean(p);
          const m = await p.page.evaluate(() => ({
            doc: document.documentElement.scrollWidth,
            body: document.body.scrollWidth,
            inner: window.innerWidth,
            h1: document.querySelector('h1')?.textContent.trim() || '',
          }));
          assert.ok(m.doc <= m.inner, `horizontal overflow: document ${m.doc} > ${m.inner}`);
          assert.ok(m.body <= m.inner, `horizontal overflow: body ${m.body} > ${m.inner}`);
          assert.ok(m.h1.length > 0, 'page has a visible heading');
        });
      });
    }
  }

  test('an unknown path renders the 404 page with a 404 status', async () => {
    for (const size of [{ width: 1280, height: 900 }, MOBILE]) {
      await withPage('no-such-page', size, async (p) => {
        assert.equal(p.response.status(), 404);
        assert.deepEqual(p.problems.badResponses, [`${server.origin}/no-such-page 404`]);
        assert.deepEqual(p.problems.console.filter((c) => !/404/.test(c)), []);
        assert.deepEqual(p.problems.pageErrors, []);
        assert.match(await p.page.title(), /404|not found/i);
        assert.ok(await p.page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
      });
    }
  });

  test('no test reached an unstubbed external host', () => {
    assert.deepEqual(externalRequests, []);
  });
});

describe('window.trackEvent on every page that has it', () => {
  const clickCta = (p) => p.page.evaluate(() => {
    const el = document.querySelector('[data-cta]');
    el.click();
    return el.getAttribute('data-cta');
  });
  const pages = Object.keys(SCRIPT_PAGES).filter((r) => r !== 'privacy.html');

  for (const rel of pages) {
    test(`${rel}: forwards to zaraz and goatcounter`, async () => {
      const init = `window.__calls=[];
        window.zaraz={track:(...a)=>__calls.push(['zaraz',...a])};
        window.goatcounter={count:(...a)=>__calls.push(['gc',...a])};`;
      await withPage(rel, { init }, async (p) => {
        const label = await clickCta(p);
        assert.deepEqual(await p.page.evaluate(() => window.__calls), [
          ['zaraz', 'cta_click', { label }],
          ['gc', { path: `cta/${label}`, title: label, event: true }],
        ]);
        await p.page.evaluate(() => window.trackEvent('direct'));
        assert.equal((await p.page.evaluate(() => window.__calls)).length, 4);
        clean(p);
      });
    });

    test(`${rel}: is harmless with no tracker, a tracker lacking its method, or a throwing tracker`, async () => {
      const scenarios = [
        '',
        'window.zaraz={};window.goatcounter={count:1};',
        'window.zaraz={track(){throw new Error("zaraz down")}};',
        'window.goatcounter={count(){throw new Error("goatcounter down")}};',
      ];
      for (const init of scenarios) {
        await withPage(rel, { init }, async (p) => {
          await clickCta(p);
          clean(p);
        });
      }
    });

    test(`${rel}: a click that is not on a [data-cta] element tracks nothing`, async () => {
      const init = 'window.__calls=[];window.zaraz={track:(...a)=>__calls.push(a)};';
      await withPage(rel, { init }, async (p) => {
        await p.page.evaluate(() => document.body.click());
        assert.deepEqual(await p.page.evaluate(() => window.__calls), []);
      });
    });
  }
});

describe('Cloudflare beacon', () => {
  const withBeacon = Object.keys(SCRIPT_PAGES).filter((r) => r !== 'privacy.html');

  for (const rel of withBeacon) {
    test(`${rel}: injects the deferred module beacon carrying the token`, async () => {
      await withPage(rel, {}, async (p) => {
        assert.ok(p.seen.includes(BEACON), 'the beacon was requested');
        const b = await p.page.evaluate(() => {
          const s = document.querySelector('script[data-cf-beacon]');
          return { type: s.type, defer: s.defer, src: s.src, cfg: s.getAttribute('data-cf-beacon') };
        });
        assert.deepEqual({ ...b, cfg: JSON.parse(b.cfg) }, { type: 'module', defer: true, src: BEACON, cfg: { token: TOKEN } });
        clean(p);
      });
    });
  }

  test('index.html: with no token configured no beacon is added', async () => {
    // The shipped page always sets a token, so intercept the assignment to window.SANOJ_ANALYTICS and blank it.
    const init = `Object.defineProperty(window,'SANOJ_ANALYTICS',{configurable:true,get(){return{cfToken:''}},set(){}});`;
    await withPage('index.html', { init }, async (p) => {
      assert.equal(await p.page.evaluate(() => document.querySelector('script[data-cf-beacon]')), null);
      assert.equal(p.seen.includes(BEACON), false);
      clean(p);
    });
  });
});

describe('index.html', () => {
  const state = (page) => page.evaluate(() => ({
    expanded: document.getElementById('menu-btn').getAttribute('aria-expanded'),
    label: document.getElementById('menu-btn').getAttribute('aria-label'),
    shown: document.getElementById('mobile-menu').getBoundingClientRect().height > 0,
  }));
  const OPEN = { expanded: 'true', label: 'Close navigation menu', shown: true };
  const CLOSED = { expanded: 'false', label: 'Open navigation menu', shown: false };

  test('fills in the current year', async () => {
    await withPage('index.html', {}, async (p) => {
      const year = await p.page.$eval('#year', (e) => e.textContent);
      assert.equal(year, String(new Date().getFullYear()));
    });
  });

  test('mobile menu: button toggles it and updates the aria attributes', async () => {
    await withPage('index.html', MOBILE, async ({ page }) => {
      assert.deepEqual(await state(page), CLOSED);
      await page.click('#menu-btn');
      assert.deepEqual(await state(page), OPEN);
      await page.click('#menu-btn');
      assert.deepEqual(await state(page), CLOSED);
    });
  });

  test('mobile menu: choosing a link closes it', async () => {
    await withPage('index.html', MOBILE, async ({ page }) => {
      await page.click('#menu-btn');
      await page.click('#mobile-menu a');
      assert.deepEqual(await state(page), CLOSED);
    });
  });

  test('mobile menu: Escape closes it and returns focus to the button; other keys and a closed menu are left alone', async () => {
    await withPage('index.html', MOBILE, async ({ page }) => {
      await page.keyboard.press('Escape');
      assert.deepEqual(await state(page), CLOSED);
      await page.click('#menu-btn');
      await page.keyboard.press('a');
      assert.deepEqual(await state(page), OPEN);
      await page.focus('#mobile-menu a'); // focus must move back, not merely still be on the button
      await page.keyboard.press('Escape');
      assert.deepEqual(await state(page), CLOSED);
      assert.equal(await page.evaluate(() => document.activeElement.id), 'menu-btn');
    });
  });

  test('mobile menu: a click outside the header closes it, a click inside it does not', async () => {
    await withPage('index.html', MOBILE, async ({ page }) => {
      await page.mouse.click(2, 805); // outside the header
      assert.deepEqual(await state(page), CLOSED);
      await page.click('#menu-btn');
      await page.evaluate(() => document.querySelector('header').click());
      assert.deepEqual(await state(page), OPEN);
      await page.mouse.click(2, 805);
      assert.deepEqual(await state(page), CLOSED);
    });
  });
});

describe('privacy.html', () => {
  test('fills in the current year', async () => {
    await withPage('privacy.html', {}, async (p) => {
      assert.equal(await p.page.$eval('#year', (e) => e.textContent), String(new Date().getFullYear()));
      clean(p);
    });
  });

  test('the index marks the section in view as the page scrolls', async () => {
    await withPage('privacy.html', { height: 800 }, async ({ page }) => {
      const sections = await page.$$eval('.doc-sec', (els) => els.map((e) => e.id));
      assert.ok(sections.length >= 2);
      const expected = () => page.evaluate(() => {
        // Same band as the page's observer: 30% to 40% down the viewport.
        const lo = innerHeight * 0.3;
        const hi = innerHeight * 0.4;
        const hit = [...document.querySelectorAll('.doc-sec')].find((s) => {
          const r = s.getBoundingClientRect();
          return r.top <= hi && r.bottom >= lo;
        });
        return hit ? hit.id : null;
      });
      const marked = () => page.$$eval('.doc-index a[aria-current]', (a) => a.map((x) => x.getAttribute('href').slice(1)));
      const settle = (pg) => pg.evaluate(() => new Promise((r) =>
        setTimeout(() => requestAnimationFrame(() => requestAnimationFrame(r)), 150)));
      let reached = 0;
      for (const id of sections) {
        await page.evaluate((i) => {
          const el = document.getElementById(i);
          scrollTo(0, el.getBoundingClientRect().top + scrollY - innerHeight * 0.35);
        }, id);
        await settle(page);
        const want = (await expected()) ?? '';
        await page.waitForFunction(
          (w) => [...document.querySelectorAll('.doc-index a[aria-current]')].map((a) => a.getAttribute('href').slice(1)).join() === w,
          { timeout: 5000 },
          want,
        );
        assert.deepEqual(await marked(), want ? [want] : []);
        if (want) reached++;
      }
      assert.ok(reached >= 2, `only ${reached} sections were ever marked`);
      // Back at the very top no section is in the band, so nothing is marked.
      await page.evaluate(() => scrollTo(0, 0));
      await page.waitForFunction(() => document.querySelectorAll('.doc-index a[aria-current]').length === 0, { timeout: 5000 });
    });
  });

  test('without IntersectionObserver the page still loads and the index stays unmarked', async () => {
    await withPage('privacy.html', { init: 'delete window.IntersectionObserver;' }, async (p) => {
      assert.equal(await p.page.evaluate(() => 'IntersectionObserver' in window), false);
      assert.equal(await p.page.$$eval('.doc-index a[aria-current]', (a) => a.length), 0);
      assert.equal(await p.page.$eval('#year', (e) => e.textContent), String(new Date().getFullYear()));
      clean(p);
    });
  });
});

describe('business cards: share button', () => {
  const stub = {
    share: `window.__shared=[];Object.defineProperty(navigator,'share',{configurable:true,value:(d)=>{__shared.push(d);return Promise.resolve();}});`,
    shareRejects: `Object.defineProperty(navigator,'share',{configurable:true,value:()=>Promise.reject(new DOMException('dismissed','AbortError'))});`,
    clipboard: `window.__written=[];Object.defineProperty(navigator,'share',{configurable:true,value:undefined});
      Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:(u)=>{__written.push(u);return Promise.resolve();}}});`,
    neither: `Object.defineProperty(navigator,'share',{configurable:true,value:undefined});
      Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});`,
  };
  const label = (page) => page.$eval('#share span', (e) => e.textContent);

  for (const rel of CARDS) {
    describe(rel, () => {
      test('uses navigator.share with the card title and url', async () => {
        await withPage(rel, { init: stub.share }, async (p) => {
          const want = await p.page.$eval('#share', (b) => ({ title: b.dataset.title, url: b.dataset.url }));
          await p.page.click('#share');
          assert.deepEqual(await p.page.evaluate(() => window.__shared), [want]);
          clean(p);
        });
      });

      test('a dismissed share sheet is swallowed', async () => {
        await withPage(rel, { init: stub.shareRejects }, async (p) => {
          await p.page.click('#share');
          await p.page.evaluate(() => new Promise((r) => setTimeout(r, 50)));
          clean(p);
        });
      });

      test('falls back to the clipboard, says "Link copied", then resets after about 2s', async () => {
        await withPage(rel, { init: stub.clipboard }, async (p) => {
          const url = await p.page.$eval('#share', (b) => b.dataset.url);
          const original = await label(p.page);
          await p.page.click('#share');
          assert.deepEqual(await p.page.evaluate(() => window.__written), [url]);
          await p.page.waitForFunction(() => document.querySelector('#share span').textContent === 'Link copied');
          const t0 = Date.now();
          await p.page.waitForFunction((o) => document.querySelector('#share span').textContent === o, { timeout: 6000 }, original);
          assert.ok(Date.now() - t0 >= 1500, 'label stayed for about two seconds');
          assert.equal(original, 'Share this card');
          clean(p);
        });
      });

      test('with neither share nor clipboard the click does nothing', async () => {
        await withPage(rel, { init: stub.neither }, async (p) => {
          const before = await label(p.page);
          await p.page.click('#share');
          assert.equal(await label(p.page), before);
          clean(p);
        });
      });
    });
  }
});

describe('press pages: click-to-play trailer', () => {
  // The hub ships the same script as the kits but has no trailer link of its own, so one is added to it.
  const HUB_LINK = `document.addEventListener('DOMContentLoaded',()=>{document.body.insertAdjacentHTML('beforeend',
    '<a class="yt" href="https://www.youtube.com/watch?v=abc123" data-yt="abc123" data-title="Trailer">play</a>');});`;

  for (const rel of ['press/index.html', ...KITS]) {
    test(`${rel}: the poster link becomes an autoplaying YouTube iframe`, async () => {
      await withPage(rel, { init: rel === 'press/index.html' ? HUB_LINK : undefined }, async (p) => {
        const want = await p.page.$eval('a.yt', (a) => ({ yt: a.dataset.yt, title: a.dataset.title }));
        await p.page.click('a.yt');
        await p.page.waitForSelector('iframe');
        const f = await p.page.$eval('iframe', (i) => ({
          src: i.src, title: i.title, allow: i.allow, fs: i.allowFullscreen, yt: !!document.querySelector('a.yt'),
        }));
        assert.deepEqual(f, {
          src: `https://www.youtube-nocookie.com/embed/${want.yt}?autoplay=1`,
          title: want.title,
          allow: 'autoplay; encrypted-media; picture-in-picture',
          fs: true,
          yt: false,
        });
        assert.ok(p.seen.some((u) => u.startsWith('https://www.youtube-nocookie.com/embed/')));
      });
    });

    test(`${rel}: a click elsewhere leaves the trailer alone`, async () => {
      await withPage(rel, { init: rel === 'press/index.html' ? HUB_LINK : undefined }, async (p) => {
        await p.page.evaluate(() => document.body.click());
        assert.equal(await p.page.$$eval('iframe', (f) => f.length), 0);
        assert.equal(await p.page.$$eval('a.yt', (f) => f.length), 1);
      });
    });
  }
});

test('Chrome block coverage of every first-party inline script is 100%', () => {
  const { rows, total, hit } = coverageReport();
  const lines = rows.map((r) => `${String(r.covered).padStart(5)}/${String(r.bytes).padEnd(5)} ${r.key}`);
  console.log(`\nChrome inline-script coverage (bytes): ${hit}/${total}\n${lines.join('\n')}`);
  const missing = rows.filter((r) => r.missing.length);
  assert.deepEqual(missing.map((r) => `${r.key} -> ${r.missing.join('; ')}`), [], 'uncovered inline script code');
  assert.equal(rows.length, Object.values(SCRIPT_PAGES).reduce((a, b) => a + b, 0));
  assert.equal(hit, total);
});
