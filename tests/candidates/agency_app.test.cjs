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
      launch: '0',
      manifestUrl: '/candidate/app/manifest.webmanifest',
      pushKey: 'AQID',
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
  let subscribed = false;
  const calls = [];
  const subscription = {
    toJSON: () => ({ endpoint: 'fictional-endpoint' }),
    async unsubscribe() {
      current = null;
      return true;
    },
  };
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
      permission: 'default',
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
  vm.runInNewContext(source, {
    document: {
      getElementById: element,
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
  return { element, events, calls, manifests };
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
