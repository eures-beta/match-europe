const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const vm = require('node:vm');

const source = readFileSync('eures_beta/static/ladybird/ladybird.js', 'utf8');

function setup() {
  const timers = new Map();
  let nextTimer = 0;
  const element = (dataset = {}) => ({
    dataset,
    textContent: '',
    attributes: {},
    listeners: {},
    focus() {},
    addEventListener(name, callback) {
      this.listeners[name] = callback;
    },
    getAttribute(name) {
      return this.attributes[name];
    },
    setAttribute(name, value) {
      this.attributes[name] = value;
    },
  });
  const beetle = element();
  const pause = element({ pauseLabel: 'Pause', resumeLabel: 'Resume' });
  const message = element({ message: 'Pas touche à la bête à Bon Dieu' });
  const root = element();
  root.hidden = true;
  root.querySelector = (selector) =>
    ({ '.ladybird-beetle': beetle, '.ladybird-pause': pause, '.ladybird-message': message })[
      selector
    ];
  const document = element();
  document.hidden = false;
  document.querySelector = () => root;
  vm.runInNewContext(source, {
    document,
    window: {
      setTimeout(callback, delay) {
        const id = ++nextTimer;
        timers.set(id, { callback, delay });
        return id;
      },
      clearTimeout(id) {
        timers.delete(id);
      },
    },
  });
  return { root, beetle, pause, message, timers, document };
}

test('a click shows the message for exactly one second, without a blocking alert', () => {
  const { root, beetle, message, timers } = setup();
  assert.equal(root.hidden, false);
  assert.equal(message.textContent, '');
  beetle.listeners.click();
  assert.equal(message.textContent, 'Pas touche à la bête à Bon Dieu');
  const [timer] = timers.values();
  assert.equal(timer.delay, 1000);
  timer.callback();
  assert.equal(message.textContent, '');
});

test('repeated clicks restart the full second instead of closing the latest message early', () => {
  const { beetle, timers, message } = setup();
  beetle.listeners.click();
  const [oldId] = timers.keys();
  beetle.listeners.click();
  assert.equal(timers.has(oldId), false);
  assert.equal(timers.size, 1);
  assert.equal(message.textContent, message.dataset.message);
});

test('only clicking the insect pauses it, and the revealed control resumes it', () => {
  const { root, pause, beetle } = setup();
  beetle.listeners.click();
  assert.equal(pause.hidden, false);
  assert.equal(root.dataset.paused, 'true');
  assert.equal(pause.getAttribute('aria-pressed'), 'true');
  assert.equal(pause.getAttribute('aria-label'), 'Resume');
  pause.listeners.click();
  assert.equal(root.dataset.paused, 'false');
  assert.equal(pause.hidden, true);
  assert.equal(pause.getAttribute('aria-label'), 'Pause');
});

test('background tabs pause independently of the visitor pause choice', () => {
  const { root, document, beetle } = setup();
  beetle.listeners.click();
  document.hidden = true;
  document.listeners.visibilitychange();
  assert.equal(root.dataset.background, 'true');
  document.hidden = false;
  document.listeners.visibilitychange();
  assert.equal(root.dataset.background, 'false');
  assert.equal(root.dataset.paused, 'true');
});

test('pages without the component do not install handlers', () => {
  vm.runInNewContext(source, { document: { querySelector: () => null } });
});
