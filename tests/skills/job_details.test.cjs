const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function harness(role = 'candidate', initial = '{}') {
  class Element {
    constructor(tag) {
      this.tag = tag;
      this.children = [];
      this.dataset = {};
      this.listeners = {};
    }
    append(child) {
      this.children.push(child);
      child.parent = this;
    }
    addEventListener(name, callback) {
      this.listeners[name] = callback;
    }
    dispatchEvent(event) {
      this.listeners[event.type]?.(event);
    }
    querySelector() {
      return this.children.find((child) => child.dataset.detailControls);
    }
    remove() {
      this.parent.children = this.parent.children.filter((child) => child !== this);
    }
  }
  const root = new Element('section');
  root.dataset = {
    role,
    detailHeading: 'Job details',
    detailHelp: 'Optional',
    detailSearch: 'Filter',
    detailUnknown: 'To clarify',
    detailRequired: 'Essential',
    detailPreferred: 'An advantage',
    detailTraining: 'Training possible',
    detailIndependent: 'Independent',
    detailAssisted: 'Assisted',
    detailLearning: 'Learning',
    detailNot_practised: 'Not practised',
  };
  const field = new Element('input');
  field.value = initial;
  const box = new Element('div');
  const target = {
    occupation: 'job',
    box,
    data: {
      jobDetails: [
        { id: 'gas:maintenance', label: 'Gas maintenance' },
        { id: 'pellets:repair', label: 'Pellets repair' },
      ],
    },
  };
  const context = {
    document: {
      querySelector: () => root,
      getElementById: () => field,
      createElement: (tag) => new Element(tag),
    },
    window: { meSkillTargets: () => [target] },
    Event: class {
      constructor(type) {
        this.type = type;
      }
    },
  };
  vm.runInNewContext(
    fs.readFileSync(
      path.join(__dirname, '../../eures_beta/skills/static/skills/job-details.js'),
      'utf8',
    ),
    context,
  );
  const section = box.children[0];
  const open = () => {
    section.open = true;
    section.listeners.toggle();
    return section.children[1];
  };
  const values = () => JSON.parse(field.value);
  return { context, field, box, section, open, values };
}

test('details are optional, lazy and distinct; candidate choices survive reopening', () => {
  const h = harness();
  assert.equal(h.section.children.length, 1);
  let body = h.open();
  const select = body.children[2].children[0].children[0];
  assert.equal(select.children.length, 5);
  select.value = 'assisted';
  select.listeners.change();
  assert.deepEqual(h.values(), { job: { 'gas:maintenance': 'assisted' } });
  body = h.open();
  assert.equal(body.children[2].children[0].children[0].value, 'assisted');
  const search = body.children[1].children[0];
  search.value = 'pellets';
  search.listeners.input();
  assert.equal(body.children[2].hidden, true);
  assert.equal(body.children[3].hidden, false);
});

test('supported employer proposals merge without replacing existing requirements', () => {
  const h = harness('employer', '{"job":{"gas:maintenance":"required"}}');
  const api = h.context.window.meJobDetails;
  assert.equal(api.applySuggestions('job', [{ uri: 'invented', requirement: 'required' }]), false);
  assert.equal(
    api.applySuggestions('job', [
      { uri: 'gas:maintenance', requirement: 'preferred' },
      { uri: 'pellets:repair', requirement: 'training' },
    ]),
    true,
  );
  assert.deepEqual(h.values(), {
    job: { 'gas:maintenance': 'required', 'pellets:repair': 'training' },
  });
  api.sync([]);
  assert.deepEqual(h.values(), {});
  assert.equal(
    api.applySuggestions('job', [{ uri: 'pellets:repair', requirement: 'training' }]),
    false,
  );
});
