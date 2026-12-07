const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function harness(fetch, initial = '{}', role = 'candidate') {
  class Element {
    constructor(tag = 'div') {
      this.tag = tag;
      this.children = [];
      this.listeners = {};
      this.value = '';
      this.dataset = {};
      this.isConnected = true;
    }
    focus() {
      this.focused = true;
    }
    append(node) {
      this.children.push(node);
      node.parent = this;
    }
    replaceChildren() {
      this.children = [];
    }
    setAttribute(key, value) {
      this[key] = value;
    }
    addEventListener(name, callback) {
      this.listeners[name] = callback;
    }
    dispatchEvent(event) {
      this.listeners[event.type]?.(event);
    }
    querySelector(selector) {
      return this.children.find(
        (node) => selector === '[data-offer-proposal-panel]' && node.dataset.offerProposalPanel,
      );
    }
    remove() {
      this.isConnected = false;
      this.parent.children = this.parent.children.filter((node) => node !== this);
    }
  }
  const form = new Element('form');
  const root = new Element('section');
  const jobs = new Element();
  const priorityStatus = new Element('p');
  priorityStatus.dataset = {
    empty: 'Choose an occupation',
    missing: 'Add priority skills',
    ready: 'Priorities selected',
  };
  const field = new Element('input');
  field.value = initial;
  const selected = [];
  root.dataset = {
    role,
    skills: 'Skills',
    behaviours: 'Behaviours',
    wait: 'Please wait',
    slow: 'Taking longer than usual',
    error: 'Try later',
    retry: 'Retry',
    simulation: 'Simulation',
    heading: 'Skills',
    required: 'Choose a skill and a behaviour',
  };
  root.closest = () => form;
  root.querySelector = (selector) =>
    selector === '[data-priority-skill-status]' ? priorityStatus : jobs;
  form.querySelectorAll = () =>
    selected.map((uri) => ({
      value: uri.startsWith('rome:') ? uri : 'esco:' + uri,
      dataset: {
        skillReference:
          uri === 'rome:D1102'
            ? 'http://data.europa.eu/esco/occupation/1aadb308-432a-4d01-b54b-b4f7f76dd419'
            : uri,
      },
    }));
  form.querySelector = () => ({ value: 'private-draft-token' });
  const timers = new Map();
  const context = {
    document: {
      querySelector: () => root,
      getElementById: () => field,
      createElement: (tag) => new Element(tag),
      documentElement: { lang: 'en' },
      cookie: 'csrftoken=fixture',
    },
    window: { meOccupation: { collect: () => ({ uris: selected, skill_references: selected }) } },
    fetch,
    Map,
    AbortController,
    setTimeout(callback, delay) {
      timers.set(delay, callback);
      return delay;
    },
    clearTimeout: (delay) => timers.delete(delay),
    Event: class {
      constructor(type) {
        this.type = type;
      }
    },
  };
  vm.runInNewContext(
    fs.readFileSync(
      path.join(__dirname, '../../eures_beta/skills/static/skills/continuous.js'),
      'utf8',
    ),
    context,
  );
  const change = () =>
    role === 'candidate'
      ? form.listeners.change({ target: { name: 'occupation_references' } })
      : context.window.meOccupationSkills.update();
  const all = () => {
    const out = [];
    const walk = (node) => {
      out.push(node);
      node.children.forEach(walk);
    };
    walk(jobs);
    return out;
  };
  return { root, jobs, field, selected, change, all, context, priorityStatus, form, timers };
}
const settle = async () => {
  for (let i = 0; i < 12; i++) await Promise.resolve();
};
const response = {
  ok: true,
  json: async () => ({
    label: 'Official occupation',
    skills: Array.from({ length: 8 }, (_, i) => ['skill-' + i, 'Official skill ' + i]),
    behaviours: [],
    simulated: true,
  }),
};

async function offerHarness(proposals, delayed = false) {
  let finish;
  const calls = [];
  const h = harness(
    async (_url, options) => {
      const payload = JSON.parse(options.body);
      if (!payload.offer) return response;
      calls.push(payload);
      if (delayed)
        return new Promise((resolve) => {
          finish = resolve;
        });
      return { ok: true, json: async () => ({ proposals, simulated: false }) };
    },
    '{}',
    'employer',
  );
  h.selected.push('occupation');
  h.change();
  await settle();
  const description = { value: 'Maintain boilers. <script>alert(1)</script>' };
  const profile = { value: 'Customer service' };
  h.form.querySelector = (selector) =>
    selector.includes('desiredProfile') ? profile : description;
  Object.assign(h.root.dataset, {
    propose: 'Propose',
    proposalApply: 'Apply',
    proposalReview: 'Review excerpts',
    proposalWait: 'Waiting',
    proposalNone: 'No proposals',
    proposalStale: 'Text changed',
    proposalLimit: 'Check limits',
  });
  vm.runInNewContext(
    fs.readFileSync(
      path.join(__dirname, '../../eures_beta/skills/static/skills/offer-suggestions.js'),
      'utf8',
    ),
    h.context,
  );
  h.root.listeners['me-skills-rendered']({
    detail: { occupation: 'occupation', box: h.jobs.children[0] },
  });
  return {
    ...h,
    description,
    profile,
    calls,
    finish: () => finish({ ok: true, json: async () => ({ proposals, simulated: false }) }),
  };
}

const offerProposal = {
  uri: 'skill-extra',
  group: 'skills',
  label: 'Maintain boilers',
  language: 'en',
  field: 'description',
  quote: '<script>alert(1)</script>',
};

test('offer proposals include literal excerpts and only enter declarations after explicit application', async () => {
  const h = await offerHarness([offerProposal]);
  const ask = h.all().find((node) => node.tag === 'button' && node.textContent === 'Propose');
  await ask.listeners.click();
  assert.equal(h.calls[0].offer.description, h.description.value);
  assert.deepEqual(JSON.parse(h.field.value).occupation.skills, []);
  const quote = h.all().find((node) => node.tag === 'blockquote');
  assert.equal(quote.textContent, '<script>alert(1)</script>');
  assert.equal(quote.innerHTML, undefined);
  h.all()
    .find((node) => node.tag === 'button' && node.textContent === 'Apply')
    .listeners.click();
  assert.deepEqual(JSON.parse(h.field.value).occupation.skills, ['skill-extra']);
});

test('changed offer context invalidates pending and displayed proposals', async () => {
  const h = await offerHarness([offerProposal], true);
  const ask = h.all().find((node) => node.tag === 'button' && node.textContent === 'Propose');
  const pending = ask.listeners.click();
  h.description.value = 'Changed duties';
  h.form.listeners.input();
  h.finish();
  await pending;
  assert.equal(
    h.all().some((node) => node.textContent === 'Apply'),
    false,
  );
  assert.ok(h.all().some((node) => node.textContent === 'Text changed'));
  assert.deepEqual(JSON.parse(h.field.value).occupation.skills, []);
});

test('checked technical proposals are passed separately without consuming a priority', async () => {
  const detail = {
    uri: 'heating:gas:maintenance',
    group: 'technical_details',
    label: 'Gas maintenance',
    language: 'en',
    field: 'description',
    quote: 'Maintain boilers',
    requirement: 'required',
  };
  const h = await offerHarness([detail]);
  const applied = [];
  h.context.window.meJobDetails = {
    applySuggestions: (occupation, proposals) => {
      applied.push({ occupation, proposals });
      return true;
    },
  };
  await h
    .all()
    .find((node) => node.tag === 'button' && node.textContent === 'Propose')
    .listeners.click();
  assert.equal(applied.length, 0);
  h.all()
    .find((node) => node.tag === 'button' && node.textContent === 'Apply')
    .listeners.click();
  assert.equal(applied.length, 1);
  assert.equal(applied[0].proposals[0].uri, detail.uri);
  assert.deepEqual(JSON.parse(h.field.value).occupation.skills, []);
});

test('applying proposals never overwrites existing priorities or exceeds their limits', async () => {
  const h = await offerHarness([offerProposal]);
  h.context.window.meOccupationSkills.load({
    occupation: { skills: ['skill-0', 'skill-1', 'skill-2', 'skill-3', 'skill-4'], behaviours: [] },
  });
  const before = h.field.value;
  assert.equal(
    h.context.window.meOccupationSkills.applySuggestions('occupation', [offerProposal]),
    false,
  );
  assert.equal(h.field.value, before);
  assert.equal(
    h.context.window.meOccupationSkills.applySuggestions('removed-occupation', [offerProposal]),
    false,
  );
});

test('employer guidance follows explicit priorities and never selects them automatically', async () => {
  const employerResponse = {
    ok: true,
    json: async () => ({ ...(await response.json()), behaviours: [['behaviour-1', 'Teamwork']] }),
  };
  const h = harness(async () => employerResponse, '{}', 'employer');
  assert.equal(h.priorityStatus.textContent, 'Choose an occupation');
  assert.equal(h.context.window.meOccupationSkills.validate(), false);
  assert.equal(h.root.focused, true);
  h.selected.push('occupation');
  h.change();
  await settle();
  assert.equal(h.priorityStatus.textContent, 'Add priority skills');
  const inputs = h.all().filter((node) => node.tag === 'input');
  assert.ok(inputs.every((input) => !input.checked));
  inputs[0].checked = true;
  h.all()
    .find((node) => node.tag === 'fieldset')
    .listeners.change();
  assert.equal(h.priorityStatus.textContent, 'Add priority skills');
  assert.equal(h.context.window.meOccupationSkills.validate(), false);
  const behaviour = inputs.find((input) => input.value === 'behaviour-1');
  behaviour.checked = true;
  h.all()
    .filter((node) => node.tag === 'fieldset')[1]
    .listeners.change();
  assert.equal(h.context.window.meOccupationSkills.validate(), true);
  assert.equal(h.priorityStatus.textContent, 'Priorities selected');
  h.selected.push('second-occupation');
  h.change();
  await settle();
  assert.equal(h.priorityStatus.textContent, 'Add priority skills');
  assert.deepEqual(JSON.parse(h.field.value).occupation.skills, ['skill-0']);
  h.selected.pop();
  h.change();
  assert.equal(h.priorityStatus.textContent, 'Priorities selected');
});

test('starts empty, persists explicit choices with cap five, and clears deselected occupations', async () => {
  const requests = [];
  const h = harness(async (url, options) => {
    requests.push(JSON.parse(options.body));
    return response;
  }, 'null');
  assert.equal(h.jobs.children.length, 0);
  h.selected.push('occupation');
  h.change();
  await settle();
  assert.equal(requests[0].token, 'private-draft-token');
  assert.equal(requests[0].role, 'candidate');
  const inputs = h.all().filter((node) => node.tag === 'input');
  assert.equal(inputs.length, 8);
  assert.ok(inputs.every((input) => !input.checked));
  inputs.slice(0, 5).forEach((input) => {
    input.checked = true;
  });
  h.all()
    .find((node) => node.tag === 'fieldset')
    .listeners.change();
  assert.equal(JSON.parse(h.field.value).occupation.skills.length, 5);
  assert.equal(inputs[5].disabled, true);
  h.selected.pop();
  h.change();
  assert.equal(h.field.value, '{}');
  assert.equal(h.jobs.children.length, 0);
});

test('saved employer choices survive loading and failure offers an explicit retry', async () => {
  let fail = true;
  const h = harness(
    async () => {
      if (fail) throw Error('network');
      return response;
    },
    '{}',
    'employer',
  );
  h.selected.push('occupation');
  h.change();
  await settle();
  const retry = h.all().find((node) => node.tag === 'button');
  assert.ok(retry);
  h.context.window.meOccupationSkills.load({ occupation: { skills: ['skill-1'], behaviours: [] } });
  fail = false;
  retry.listeners.click();
  await settle();
  assert.equal(
    h
      .all()
      .filter((node) => node.tag === 'input')
      .find((input) => input.value === 'skill-1').checked,
    true,
  );
  assert.match(h.context.window.meOccupationSkills.summary(), /Official skill 1/);
});

test('late response after removing a selected occupation cannot restore its choices', async () => {
  let finish;
  const h = harness(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  h.selected.push('occupation');
  h.change();
  h.selected.pop();
  h.change();
  finish(response);
  await settle();
  assert.equal(h.jobs.children.length, 0);
  assert.equal(h.field.value, '{}');
});

test('ROME baker and ESCO baker share one list and preserve choices when one reference is removed', async () => {
  const uri = 'http://data.europa.eu/esco/occupation/1aadb308-432a-4d01-b54b-b4f7f76dd419';
  const calls = [];
  const h = harness(async (_url, options) => {
    calls.push(JSON.parse(options.body).occupation);
    return {
      ok: true,
      json: async () => ({ label: 'Baker', skills: [['s1', 'Knead']], behaviours: [] }),
    };
  });
  h.selected.push('rome:D1102', uri);
  h.change();
  await new Promise((resolve) => setImmediate(resolve));
  assert.deepEqual(calls, [uri]);
  assert.equal(h.jobs.children.length, 1);
  h.selected.shift();
  h.change();
  assert.equal(h.jobs.children.length, 1);
  assert.deepEqual(calls, [uri]);
});

test('shows a slow-service hint while keeping the result usable', async () => {
  let finish;
  const h = harness(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  h.selected.push('occupation');
  h.change();
  const status = h.all().find((node) => node.role === 'status');
  assert.equal(status.textContent, 'Please wait');
  h.timers.get(5000)();
  assert.equal(status.textContent, 'Taking longer than usual');
  finish(response);
  await settle();
  assert.equal(h.timers.size, 0);
  assert.ok(h.all().some((node) => node.tag === 'fieldset'));
});
