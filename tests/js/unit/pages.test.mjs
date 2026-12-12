import assert from 'node:assert/strict';
import test, { describe } from 'node:test';
import { KITS, SCRIPT_PAGES, inlineScripts, readPage } from '../lib/scripts.mjs';
import { click, loadPage, ready, setNavigator } from './harness.mjs';

const TOKEN = '54eec4ca55f14407903cc0e5da73ca10';

test('each page carries the expected number of first-party inline scripts', () => {
  for (const [page, n] of Object.entries(SCRIPT_PAGES)) {
    assert.equal(inlineScripts(readPage(page)).length, n, page);
  }
  assert.equal(inlineScripts(readPage('404.html')).length, 0);
});

// Shared behaviour: window.trackEvent and the data-cta click listener.
function trackEventSuite(load, ctaSelector) {
  const cta = (window) => window.document.querySelector(ctaSelector);

  test('trackEvent forwards to zaraz and goatcounter when both exist', async () => {
    const { window } = await load();
    const calls = [];
    window.zaraz = { track: (...a) => calls.push(['zaraz', ...a]) };
    window.goatcounter = { count: (...a) => calls.push(['gc', ...a]) };
    window.trackEvent('hello');
    // Round-trip through JSON: objects built inside the jsdom realm have a different Object prototype.
    assert.deepEqual(JSON.parse(JSON.stringify(calls)), [
      ['zaraz', 'cta_click', { label: 'hello' }],
      ['gc', { path: 'cta/hello', title: 'hello', event: true }],
    ]);
  });

  test('trackEvent is a no-op when neither tracker is present', async () => {
    const { window } = await load();
    assert.doesNotThrow(() => window.trackEvent('x'));
  });

  test('trackEvent ignores trackers without the expected method', async () => {
    const { window } = await load();
    window.zaraz = {};
    window.goatcounter = { count: 'nope' };
    assert.doesNotThrow(() => window.trackEvent('x'));
  });

  test('trackEvent swallows errors from either tracker', async () => {
    const { window } = await load();
    window.zaraz = { track() { throw new Error('zaraz down'); } };
    window.goatcounter = { count() { throw new Error('unreachable'); } };
    assert.doesNotThrow(() => window.trackEvent('x'));
    delete window.zaraz;
    window.goatcounter = { count() { throw new Error('gc down'); } };
    assert.doesNotThrow(() => window.trackEvent('x'));
  });

  test('clicking a [data-cta] element tracks its label, other clicks do not', async () => {
    const { window } = await load();
    const labels = [];
    window.trackEvent = (l) => labels.push(l);
    const el = cta(window);
    assert.ok(el, 'page has a data-cta element');
    click(window, el);
    click(window, window.document.body);
    assert.deepEqual(labels, [el.getAttribute('data-cta')]);
  });
}

describe('index.html', () => {
  const load = async () => {
    const page = await loadPage('index.html');
    ready(page.window);
    return page;
  };

  describe('analytics', () => {
    trackEventSuite(load, '[data-cta]');

    test('injects the Cloudflare beacon with the token', async () => {
      const { window, document } = await load();
      assert.equal(window.SANOJ_ANALYTICS.cfToken, TOKEN);
      const beacon = document.querySelector('script[data-cf-beacon]');
      assert.equal(beacon.type, 'module');
      assert.equal(beacon.defer, true);
      assert.equal(beacon.src, 'https://static.cloudflareinsights.com/beacon.min.js');
      assert.deepEqual(JSON.parse(beacon.getAttribute('data-cf-beacon')), { token: TOKEN });
    });

    test('adds no beacon when the token is empty', async () => {
      // The shipped page always sets a token, so swap the assignment for a setter that blanks it.
      const { document } = await loadPage('index.html', {
        before(window) {
          Object.defineProperty(window, 'SANOJ_ANALYTICS', {
            configurable: true,
            get: () => ({ cfToken: '' }),
            set() {},
          });
        },
      });
      assert.equal(document.querySelector('script[data-cf-beacon]'), null);
    });
  });

  describe('mobile menu', () => {
    const state = (document) => ({
      hidden: document.getElementById('mobile-menu').classList.contains('hidden'),
      expanded: document.getElementById('menu-btn').getAttribute('aria-expanded'),
      label: document.getElementById('menu-btn').getAttribute('aria-label'),
    });

    test('the button toggles the menu and its aria state', async () => {
      const { window, document } = await load();
      const btn = document.getElementById('menu-btn');
      click(window, btn);
      assert.deepEqual(state(document), { hidden: false, expanded: 'true', label: 'Close navigation menu' });
      click(window, btn);
      assert.deepEqual(state(document), { hidden: true, expanded: 'false', label: 'Open navigation menu' });
    });

    test('choosing a menu link closes the menu', async () => {
      const { window, document } = await load();
      click(window, document.getElementById('menu-btn'));
      const link = document.querySelector('#mobile-menu a');
      link.addEventListener('click', (e) => e.preventDefault());
      click(window, link);
      assert.equal(state(document).expanded, 'false');
      assert.equal(state(document).hidden, true);
    });

    test('Escape closes an open menu and returns focus to the button', async () => {
      const { window, document } = await load();
      const btn = document.getElementById('menu-btn');
      click(window, btn);
      document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      assert.equal(state(document).expanded, 'false');
      assert.equal(document.activeElement, btn);
    });

    test('Escape does nothing when closed, and other keys do nothing when open', async () => {
      const { window, document } = await load();
      const btn = document.getElementById('menu-btn');
      document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'Escape' }));
      assert.notEqual(document.activeElement, btn);
      click(window, btn);
      document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'a' }));
      assert.equal(state(document).expanded, 'true');
    });

    test('a click outside the header closes the menu, a click inside it does not', async () => {
      const { window, document } = await load();
      const btn = document.getElementById('menu-btn');
      click(window, btn);
      click(window, document.querySelector('header'));
      assert.equal(state(document).expanded, 'true');
      click(window, document.querySelector('main') || document.body);
      assert.equal(state(document).expanded, 'false');
    });

    test('outside clicks while the menu is closed leave it closed', async () => {
      const { window, document } = await load();
      click(window, document.body);
      assert.deepEqual(state(document), { hidden: true, expanded: 'false', label: 'Open navigation menu' });
    });
  });

  describe('year', () => {
    test('is filled with the current year', async () => {
      const { document } = await load();
      assert.equal(document.getElementById('year').textContent, String(new Date().getFullYear()));
    });

    test('a missing year element is tolerated', async () => {
      const { window, document } = await loadPage('index.html', {
        before: (w) => w.document.getElementById('year').remove(),
      });
      assert.doesNotThrow(() => ready(window));
      assert.equal(document.getElementById('year'), null);
    });
  });
});

describe('privacy.html', () => {
  class FakeObserver {
    static last;
    constructor(cb, opts) {
      this.cb = cb;
      this.opts = opts;
      this.targets = [];
      FakeObserver.last = this;
    }
    observe(el) { this.targets.push(el); }
  }
  const withObserver = (w) => { w.IntersectionObserver = FakeObserver; };
  const current = (document) =>
    [...document.querySelectorAll('.doc-index a[aria-current]')].map((a) => a.getAttribute('href').slice(1));

  test('fills in the year', async () => {
    const { document } = await loadPage('privacy.html', { before: withObserver });
    assert.equal(document.getElementById('year').textContent, String(new Date().getFullYear()));
  });

  test('tolerates a missing year element', async () => {
    const { document } = await loadPage('privacy.html', {
      before(w) { withObserver(w); w.document.getElementById('year').remove(); },
    });
    assert.equal(document.getElementById('year'), null);
  });

  test('without IntersectionObserver the index is left unmarked', async () => {
    const { document } = await loadPage('privacy.html');
    assert.deepEqual(current(document), []);
  });

  test('observes every section and marks the first visible one in the index', async () => {
    const { document } = await loadPage('privacy.html', { before: withObserver });
    const io = FakeObserver.last;
    const secs = [...document.querySelectorAll('.doc-sec')];
    assert.equal(io.targets.length, secs.length);
    assert.equal(io.opts.rootMargin, '-30% 0px -60% 0px');
    const entry = (el, isIntersecting) => ({ target: el, isIntersecting });

    io.cb([entry(secs[2], true), entry(secs[1], true)]);
    assert.deepEqual(current(document), [secs[1].id]);

    io.cb([entry(secs[1], false)]);
    assert.deepEqual(current(document), [secs[2].id]);

    io.cb([entry(secs[2], false)]);
    assert.deepEqual(current(document), []);
  });
});

describe('business cards', () => {
  for (const page of ['card/manoj/index.html', 'card/sahitya/index.html']) {
    describe(page, () => {
      const load = (before) => loadPage(page, { before });
      trackEventSuite(() => load(), '[data-cta]');

      test('injects the Cloudflare beacon', async () => {
        const { document } = await load();
        const beacon = document.querySelector('script[data-cf-beacon]');
        assert.equal(beacon.src, 'https://static.cloudflareinsights.com/beacon.min.js');
        assert.deepEqual(JSON.parse(beacon.getAttribute('data-cf-beacon')), { token: TOKEN });
      });

      test('share uses navigator.share when available', async () => {
        const shared = [];
        const { window, document } = await load((w) =>
          setNavigator(w, { share: (d) => { shared.push(d); return Promise.resolve(); } }));
        const b = document.getElementById('share');
        click(window, b);
        assert.deepEqual(JSON.parse(JSON.stringify(shared)), [{ title: b.dataset.title, url: b.dataset.url }]);
      });

      test('a dismissed share sheet is swallowed', async () => {
        const { window, document } = await load((w) =>
          setNavigator(w, { share: () => Promise.reject(new Error('AbortError')) }));
        click(window, document.getElementById('share'));
        await new Promise((r) => setImmediate(r));
      });

      test('falls back to the clipboard, shows "Link copied", then resets after 2s', async () => {
        const written = [];
        const { window, document, timers } = await load((w) =>
          setNavigator(w, { clipboard: { writeText: (u) => { written.push(u); return Promise.resolve(); } } }));
        const b = document.getElementById('share');
        const label = b.querySelector('span');
        click(window, b);
        assert.deepEqual(written, [b.dataset.url]);
        await new Promise((r) => setImmediate(r));
        assert.equal(label.textContent, 'Link copied');
        assert.equal(timers.length, 1);
        assert.equal(timers[0].ms, 2000);
        timers[0].fn();
        assert.equal(label.textContent, 'Share this card');
      });

      test('with neither share nor clipboard the click does nothing', async () => {
        const { window, document } = await load();
        const label = document.querySelector('#share span');
        const before = label.textContent;
        click(window, document.getElementById('share'));
        assert.equal(label.textContent, before);
      });
    });
  }
});

describe('press pages', () => {
  // The hub carries the same script as the kits, though it has no trailer link of its own,
  // so the trailer tests add one to it.
  for (const page of ['press/index.html', ...KITS]) {
    describe(page, () => {
      const load = async () => {
        const p = await loadPage(page);
        if (page === 'press/index.html') {
          p.document.body.insertAdjacentHTML('beforeend',
            '<a class="yt" href="#" data-yt="abc123" data-title="Trailer"></a>');
        }
        return p;
      };
      trackEventSuite(load, '[data-cta]');

      test('injects the Cloudflare beacon', async () => {
        const { document } = await load();
        const beacon = document.querySelector('script[data-cf-beacon]');
        assert.equal(beacon.src, 'https://static.cloudflareinsights.com/beacon.min.js');
        assert.deepEqual(JSON.parse(beacon.getAttribute('data-cf-beacon')), { token: TOKEN });
      });

      test('clicking the trailer swaps the poster link for an autoplaying YouTube iframe', async () => {
        const { window, document } = await load();
        const link = document.querySelector('a.yt');
        const { yt, title } = link.dataset;
        const ev = click(window, link);
        assert.equal(ev.defaultPrevented, true);
        assert.equal(document.querySelector('a.yt'), null);
        const frame = document.querySelector('iframe');
        assert.equal(frame.src, `https://www.youtube-nocookie.com/embed/${yt}?autoplay=1`);
        assert.equal(frame.title, title);
        assert.equal(frame.allow, 'autoplay; encrypted-media; picture-in-picture');
        assert.equal(frame.allowFullscreen, true);
      });

      test('clicks elsewhere do not touch the trailer', async () => {
        const { window, document } = await load();
        const ev = click(window, document.body);
        assert.equal(ev.defaultPrevented, false);
        assert.ok(document.querySelector('a.yt'));
        assert.equal(document.querySelector('iframe'), null);
      });
    });
  }
});
