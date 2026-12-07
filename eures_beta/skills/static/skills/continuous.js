// One reference component, independent declarations for each business form.
(() => {
  const root = document.querySelector('[data-occupation-skills]');
  if (!root) return;
  const role = root.dataset.role;
  const field = document.getElementById('id_occupation_skills');
  const jobs = root.querySelector('[data-occupation-skill-jobs]');
  const form = root.closest('form');
  const records = new Map();
  const priorityStatus = role === 'employer' && root.querySelector('[data-priority-skill-status]');
  let state = {};
  try {
    state = JSON.parse(field.value || '{}') || {};
    if (typeof state !== 'object' || Array.isArray(state)) state = {};
  } catch {
    state = {};
  }
  function selected() {
    if (role === 'employer') {
      const selection = window.meOccupation?.collect();
      return (
        selection?.skill_references || (root.dataset.occupations || '').split(' ').filter(Boolean)
      );
    }
    return [
      ...new Set(
        [...form.querySelectorAll('input[name="occupation_references"]:checked')].map(
          (input) =>
            input.dataset?.skillReference ||
            (input.value.startsWith('esco:') ? input.value.slice(5) : input.value),
        ),
      ),
    ];
  }
  function store() {
    field.value = JSON.stringify(state);
    if (priorityStatus) {
      const occupations = selected();
      const message = !occupations.length
        ? 'empty'
        : occupations.some((uri) => !state[uri]?.skills?.length || !state[uri]?.behaviours?.length)
          ? 'missing'
          : 'ready';
      priorityStatus.textContent = priorityStatus.dataset[message];
    }
  }
  function validate() {
    const occupations = selected();
    const valid =
      occupations.length > 0 &&
      occupations.every((uri) => state[uri]?.skills?.length && state[uri]?.behaviours?.length);
    if (!valid) {
      window.meReviewSteps?.show(0);
      priorityStatus.textContent = root.dataset.required;
      priorityStatus.setAttribute('role', 'alert');
      root.focus();
    }
    return valid;
  }
  function element(tag, text, parent) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (parent) parent.append(node);
    return node;
  }
  function render(uri, record) {
    const data = record.data;
    record.box.replaceChildren();
    const heading = element('h3', data.label, record.box);
    heading.tabIndex = -1;
    heading.lang = data.labelLanguage || document.documentElement.lang;
    if (data.unavailable) element('p', root.dataset.unavailable, record.box);
    if (data.simulated) element('p', root.dataset.simulation, record.box);
    state[uri] ||= { skills: [], behaviours: [] };
    for (const [name, maximum] of [
      ['skills', 5],
      ['behaviours', 3],
    ]) {
      const options = data[name];
      if (!options.length) continue;
      const group = element('fieldset', '', record.box);
      const legend = element('legend', root.dataset[name] + ' ', group);
      const count = element('span', '', legend);
      count.setAttribute('role', 'status');
      const inputs = [];
      for (const [key, label] of options) {
        const row = element('label', '', group);
        row.className = 'pilot-choice';
        const input = element('input', '', row);
        input.type = 'checkbox';
        input.value = key;
        input.checked = (state[uri][name] || []).includes(key);
        const text = element('span', label, row);
        text.lang = data.choiceLanguages?.[key] || document.documentElement.lang;
        inputs.push(input);
      }
      function update() {
        state[uri][name] = inputs.filter((input) => input.checked).map((input) => input.value);
        count.textContent = state[uri][name].length + ' / ' + maximum;
        inputs.forEach((input) => {
          input.disabled = !input.checked && state[uri][name].length >= maximum;
        });
        store();
      }
      group.addEventListener('change', update);
      update();
    }
    store();
    if (
      root.dataset.jobDetails === 'true' ||
      (role === 'employer' && root.dataset.offerSuggestions === 'true')
    )
      root.dispatchEvent(
        new CustomEvent('me-skills-rendered', {
          detail: { occupation: uri, box: record.box, data: record.data },
        }),
      );
  }
  async function prepare(uri, record) {
    record.box.replaceChildren();
    const status = element('p', root.dataset.wait, record.box);
    status.setAttribute('role', 'status');
    const csrf =
      document.cookie
        .split('; ')
        .find((value) => value.startsWith('csrftoken='))
        ?.split('=')[1] || '';
    const controller = new AbortController();
    record.controller = controller;
    const slow = setTimeout(() => {
      status.textContent = root.dataset.slow;
    }, 5000);
    const deadline = setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch('/api/occupation-skills/', {
        method: 'POST',
        credentials: 'same-origin',
        signal: controller.signal,
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          role,
          occupation: uri,
          selection: { skills: state[uri]?.skills || [], behaviours: state[uri]?.behaviours || [] },
          language: document.documentElement.lang,
          token: form.querySelector('input[name="token"]')?.value || '',
        }),
      });
      if (!response.ok) throw new Error('unavailable');
      const data = await response.json();
      if (records.get(uri) !== record) return;
      record.data = data;
      render(uri, record);
    } catch {
      if (records.get(uri) !== record) return;
      status.textContent = root.dataset.error;
      status.setAttribute('role', 'alert');
      const retry = element('button', root.dataset.retry, record.box);
      retry.type = 'button';
      retry.addEventListener('click', () => prepare(uri, record));
    } finally {
      clearTimeout(slow);
      clearTimeout(deadline);
    }
  }
  function update() {
    const uris = selected();
    for (const [uri, record] of records) {
      if (!uris.includes(uri)) {
        record.controller?.abort();
        record.box.remove();
        records.delete(uri);
        delete state[uri];
      }
    }
    for (const uri of Object.keys(state)) if (!uris.includes(uri)) delete state[uri];
    for (const uri of uris) {
      if (records.has(uri)) continue;
      const record = { box: element('section', '', jobs) };
      records.set(uri, record);
      prepare(uri, record);
    }
    store();
    window.meJobDetails?.sync(uris);
  }
  window.meSkillTargets = () =>
    [...records]
      .filter(([, record]) => record.data)
      .map(([occupation, record]) => ({ occupation, box: record.box, data: record.data }));
  if (role === 'employer') {
    window.meOccupationSkills = {
      proposalTargets() {
        return [...records]
          .filter(([, record]) => record.data)
          .map(([occupation, record]) => ({ occupation, box: record.box, data: record.data }));
      },
      applySuggestions(uri, proposals) {
        const record = records.get(uri);
        if (!record?.data || !selected().includes(uri)) return false;
        const next = {};
        for (const [group, maximum] of [
          ['skills', 5],
          ['behaviours', 3],
        ]) {
          next[group] = [
            ...new Set([
              ...(state[uri]?.[group] || []),
              ...proposals.filter((item) => item.group === group).map((item) => item.uri),
            ]),
          ];
          if (next[group].length > maximum) return false;
        }
        for (const item of proposals) {
          if (!record.data[item.group].some(([key]) => key === item.uri))
            record.data[item.group].push([item.uri, item.label]);
          (record.data.choiceLanguages ||= {})[item.uri] = item.language;
        }
        state[uri] = next;
        render(uri, record);
        record.box.querySelector('h3')?.focus();
        field.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      },
      update,
      validate,
      collect() {
        return JSON.parse(field.value || '{}');
      },
      load(value) {
        state = value || {};
        update();
        records.forEach((record, uri) => {
          if (record.data) render(uri, record);
        });
      },
      summary() {
        return [...records]
          .filter(([, record]) => record.data)
          .map(([uri, record]) => {
            const labels = ['skills', 'behaviours'].flatMap((name) =>
              record.data[name]
                .filter(([key]) => state[uri]?.[name]?.includes(key))
                .map(([, label]) => label),
            );
            return labels.length ? record.data.label + ' : ' + labels.join(', ') : '';
          })
          .filter(Boolean)
          .join('\n');
      },
      summaryLabel: root.dataset.heading,
    };
    form.addEventListener(
      'submit',
      (event) => {
        if (!validate()) {
          event.preventDefault();
          event.stopImmediatePropagation();
        }
      },
      true,
    );
    update();
  } else {
    form.addEventListener('change', (event) => {
      if (event.target.name === 'occupation_references') update();
    });
    update();
  }
})();
