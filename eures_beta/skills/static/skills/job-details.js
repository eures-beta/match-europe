// Optional details have their own values and never consume the 5+3 priorities.
(() => {
  const root = document.querySelector('[data-job-details="true"]');
  const field = document.getElementById('id_technical_details');
  if (!root || !field) return;
  const employer = root.dataset.role === 'employer';
  const panels = new Map();
  let state;
  try {
    state = JSON.parse(field.value || '{}');
    if (!state || typeof state !== 'object' || Array.isArray(state)) state = {};
  } catch {
    state = {};
  }
  function node(tag, text, parent) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    parent.append(element);
    return element;
  }
  function store() {
    field.value = JSON.stringify(state);
    field.dispatchEvent(new Event('input', { bubbles: true }));
  }
  function mount({ detail: { occupation, box, data } }) {
    if (!data?.jobDetails?.length) return;
    const section = node('details', '', box);
    const title = node('summary', '', section);
    const refreshTitle = () =>
      (title.textContent =
        root.dataset.detailHeading + ' · ' + Object.keys(state[occupation] || {}).length);
    refreshTitle();
    const render = () => {
      section.querySelector('[data-detail-controls]')?.remove();
      if (!section.open) return;
      const body = node('div', '', section);
      body.dataset.detailControls = 'true';
      node('p', root.dataset.detailHelp, body);
      const label = node('label', root.dataset.detailSearch, body);
      const search = node('input', '', label);
      search.type = 'search';
      const rows = [];
      const options = employer
        ? ['required', 'preferred', 'training']
        : ['independent', 'assisted', 'learning', 'not_practised'];
      for (const item of data.jobDetails) {
        const wrapper = node('div', '', body);
        wrapper.className = 'review-field';
        const label = node('label', item.label + ' ', wrapper);
        const select = node('select', '', label);
        node('option', root.dataset.detailUnknown, select).value = '';
        for (const value of options)
          node(
            'option',
            root.dataset['detail' + value[0].toUpperCase() + value.slice(1)],
            select,
          ).value = value;
        select.value = state[occupation]?.[item.id] || '';
        select.addEventListener('change', () => {
          state[occupation] ||= {};
          if (select.value) state[occupation][item.id] = select.value;
          else delete state[occupation][item.id];
          refreshTitle();
          store();
        });
        rows.push({ wrapper, item });
      }
      search.addEventListener('input', () => {
        const term = search.value.toLocaleLowerCase();
        for (const { wrapper, item } of rows)
          wrapper.hidden = !item.label.toLocaleLowerCase().includes(term);
      });
    };
    section.addEventListener('toggle', render);
    panels.set(occupation, { section, render, refreshTitle, data });
  }
  root.addEventListener('me-skills-rendered', mount);
  window.meJobDetails = {
    collect: () => JSON.parse(field.value || '{}'),
    load(value) {
      state = value || {};
      for (const panel of panels.values()) {
        panel.refreshTitle();
        panel.render();
      }
      store();
    },
    sync(references) {
      for (const ref of Object.keys(state)) if (!references.includes(ref)) delete state[ref];
      for (const ref of panels.keys()) if (!references.includes(ref)) panels.delete(ref);
      store();
    },
    applySuggestions(occupation, proposals) {
      const panel = panels.get(occupation);
      if (!panel) return false;
      const allowed = new Set(panel.data.jobDetails.map((item) => item.id));
      if (
        proposals.some(
          (item) =>
            !allowed.has(item.uri) ||
            !['required', 'preferred', 'training'].includes(item.requirement),
        )
      )
        return false;
      const added = Object.fromEntries(proposals.map((item) => [item.uri, item.requirement]));
      state[occupation] = { ...added, ...(state[occupation] || {}) };
      store();
      panel.refreshTitle();
      panel.render();
      return true;
    },
  };
  for (const target of window.meSkillTargets?.() || []) mount({ detail: target });
})();
