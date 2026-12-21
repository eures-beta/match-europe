const assert = require('node:assert/strict');
const fs = require('node:fs');
const { test } = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync('eures_beta/static/candidate/app/setup.js', 'utf8');

function start({
  apple = false,
  ipad = false,
  desktop = false,
  standalone = false,
  granted = true,
  launch = false,
  priorConsent = false,
  later = false,
  configured = true,
} = {}) {
  const elements = new Map();
  const element = (id) => {
    if (!elements.has(id)) {
      elements.set(id, {
        hidden: !['app-phone-handoff', 'app-generic-help', 'app-continue'].includes(id),
        disabled: false,
        listeners: {},
        addEventListener(name, callback) {
          this.listeners[name] = callback;
        },
      });
    }
    return elements.get(id);
  };
  Object.assign(element('candidate-app'), {
    dataset: {
      launch: launch ? '1' : '0',
      manifestUrl: '/candidate/app/manifest.webmanifest',
      pushKey: configured ? 'AQID' : '',
      workerUrl: '/candidate/app/sw.js',
      subscriptionUrl: '/candidate/app/subscription/',
      disabled: 'disabled',
      enabled: 'enabled',
      denied: 'denied',
      error: 'error',
    },
    querySelector: () => ({ value: 'sample-token' }),
  });
  let current = null;
  let subscribed = priorConsent;
  const calls = [];
  const subscription = {
    toJSON: () => ({ endpoint: 'fictional-endpoint' }),
    async unsubscribe() {
      current = null;
      return true;
    },
  };
  if (priorConsent) current = subscription;
  const worker = {
    pushManager: {
      getSubscription: async () => current,
      async subscribe(options) {
        assert.equal(options.userVisibleOnly, true);
        current = subscription;
        return subscription;
      },
    },
  };
  const events = {};
  const window = {
    isSecureContext: true,
    PushManager: {},
    Notification: {
      permission: priorConsent ? 'granted' : 'default',
      async requestPermission() {
        calls.push('permission');
        this.permission = granted ? 'granted' : 'denied';
        return this.permission;
      },
    },
    matchMedia: () => ({ matches: standalone, addEventListener() {} }),
    addEventListener: (name, listener) => (events[name] = listener),
  };
  const manifests = [];
  const classes = new Set();
  const redirects = [];
  window.location = { replace: (target) => redirects.push(target) };
  element('app-continue').href = '/candidate/profile/';
  const preferences = new Map(later ? [['match-europe-app-open-profile', '1']] : []);
  vm.runInNewContext(source, {
    document: {
      getElementById: element,
      body: {
        classList: {
          toggle: (name, value) => (value ? classes.add(name) : classes.delete(name)),
        },
      },
      createElement: () => ({}),
      head: { appendChild: (node) => manifests.push(node) },
    },
    window,
    Notification: window.Notification,
    navigator: {
      userAgent: apple ? 'Mozilla iPhone' : desktop || ipad ? 'Chromium' : 'Android',
      platform: apple ? 'iPhone' : ipad ? 'MacIntel' : 'Linux',
      maxTouchPoints: ipad || desktop ? 5 : 0,
      serviceWorker: { register: async () => worker, ready: Promise.resolve(worker) },
    },
    atob,
    localStorage: {
      getItem: (key) => preferences.get(key),
      setItem: (key, value) => preferences.set(key, value),
    },
    fetch: async (url, options) => {
      assert.equal(url, '/candidate/app/subscription/');
      assert.equal(options.headers['X-CSRFToken'], 'sample-token');
      const { action } = JSON.parse(options.body);
      calls.push(action);
      if (action === 'enable') subscribed = true;
      if (action === 'disable') subscribed = false;
      return { ok: true, json: async () => ({ enabled: subscribed }) };
    },
  });
  return { element, events, calls, manifests, classes, redirects, preferences };
}

test('Safari on iPhone explains the home screen and never prompts in the browser', () => {
  const { element, calls } = start({ apple: true });
  assert.equal(element('app-apple-help').hidden, false);
  assert.equal(element('app-notification-step').hidden, true);
  assert.deepEqual(calls, []);
});

test('native install is optional and accepting install does not ask for notifications', async () => {
  const { element, events, calls } = start();
  let prompted = 0;
  events.beforeinstallprompt({
    preventDefault() {},
    prompt: async () => prompted++,
  });
  assert.equal(element('app-install').hidden, false);
  await element('app-install').listeners.click();
  assert.equal(prompted, 1);
  assert.equal(element('app-notification-step').hidden, true);
  assert.deepEqual(calls, []);
});

test('installed app asks only on click; permission and subscription can be withdrawn', async () => {
  const { element, calls } = start({ standalone: true });
  assert.equal(element('app-install-step').hidden, true);
  assert.deepEqual(calls, []);
  await element('app-enable').listeners.click();
  assert.deepEqual(calls, ['permission', 'enable']);
  assert.equal(element('app-status').textContent, 'enabled');
  assert.equal(element('app-disable').hidden, false);
  await element('app-disable').listeners.click();
  assert.deepEqual(calls, ['permission', 'enable', 'status', 'disable']);
  assert.equal(element('app-status').textContent, 'disabled');
});

test('permission refusal never subscribes and the profile stays reachable', async () => {
  const { element, calls } = start({ standalone: true, granted: false });
  await element('app-enable').listeners.click();
  assert.deepEqual(calls, ['permission']);
  assert.equal(element('app-status').textContent, 'denied');
  assert.equal(element('app-continue').hidden, false);
});

test('desktop, even with touch support and a narrow screen, only offers phone handoff', () => {
  const { element, events, manifests, calls } = start({ desktop: true });
  assert.equal(element('app-phone-handoff').hidden, false);
  assert.equal(element('app-mobile-steps').hidden, true);
  assert.equal(events.beforeinstallprompt, undefined);
  assert.deepEqual(manifests, []);
  assert.deepEqual(calls, []);
});

test('iPad with a desktop user agent gets Safari steps, not the handoff', () => {
  const { element, manifests } = start({ ipad: true });
  assert.equal(element('app-phone-handoff').hidden, true);
  assert.equal(element('app-apple-help').hidden, false);
  assert.equal(element('app-install-step').hidden, false);
  assert.equal(manifests.length, 1);
  assert.equal(manifests[0].rel, 'manifest');
});

test('iPhone launcher offers one action immediately and opens the profile after opt-in', async () => {
  const { element, calls, classes, redirects } = start({
    apple: true,
    standalone: true,
    launch: true,
  });
  assert.equal(classes.has('candidate-app-compact'), true);
  assert.equal(element('app-setup-heading').hidden, true);
  assert.equal(element('app-notification-details').hidden, true);
  assert.equal(element('app-launch-heading').hidden, false);
  assert.equal(element('app-enable').hidden, false);
  assert.equal(element('app-later-label').hidden, false);
  assert.deepEqual(calls, []);
  await element('app-enable').listeners.click();
  assert.deepEqual(calls, ['permission', 'enable']);
  assert.deepEqual(redirects, ['/candidate/profile/']);
});

test('launcher skips the invitation if notifications already work or were postponed', async () => {
  const enabled = start({ apple: true, standalone: true, launch: true, priorConsent: true });
  assert.equal(enabled.element('app-enable').hidden, true);
  await new Promise(setImmediate);
  assert.deepEqual(enabled.calls, ['status']);
  assert.deepEqual(enabled.redirects, ['/candidate/profile/']);
  const postponed = start({ apple: true, standalone: true, launch: true, later: true });
  assert.deepEqual(postponed.calls, []);
  assert.deepEqual(postponed.redirects, ['/candidate/profile/']);
});

test('the compact screen is not shown when push is unavailable', () => {
  const { element, classes, calls } = start({
    apple: true,
    standalone: true,
    launch: true,
    configured: false,
  });
  assert.equal(classes.has('candidate-app-compact'), false);
  assert.equal(element('app-no-push').hidden, false);
  assert.equal(element('app-enable').hidden, true);
  assert.deepEqual(calls, []);
});
