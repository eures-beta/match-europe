// Contextual proposals stay separate from the declarations until explicitly applied.
(() => {
  const root = document.querySelector('[data-offer-suggestions="true"]');
  if (!root) return;
  const form = root.closest('form');
  const context = () =>
    Object.fromEntries(
      ['description', 'desiredProfile'].map((key) => [
        key,
        form.querySelector('[name="' + key + '"]')?.value || '',
      ]),
    );
  const active = new Map();
  form.addEventListener('input', () => {
    for (const [box, invalidate] of active) {
      if (!box.isConnected) active.delete(box);
      else invalidate();
    }
  });
  function node(tag, text, parent) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    parent.append(element);
    return element;
  }
  function mount(event) {
    const { occupation, box } = event.detail;
    if (box.querySelector('[data-offer-proposal-panel]')) return;
    const panel = node('section', '', box);
    panel.dataset.offerProposalPanel = 'true';
    panel.className = 'offer-suggestions';
    const ask = node('button', root.dataset.propose, panel);
    ask.type = 'button';
    ask.className = 'btn btn-outline-primary';
    const status = node('p', '', panel);
    status.setAttribute('role', 'status');
    const result = node('div', '', panel);
    let snapshot = '';
    let apply;
    function invalidate() {
      if (snapshot && snapshot !== JSON.stringify(context())) {
        result.replaceChildren();
        status.textContent = root.dataset.proposalStale;
        apply = null;
        snapshot = '';
      }
    }
    active.set(box, invalidate);
    ask.addEventListener('click', async () => {
      const offer = context();
      if (!offer.description.trim() && !offer.desiredProfile.trim()) {
        status.textContent = root.dataset.proposalEmpty;
        return;
      }
      snapshot = JSON.stringify(offer);
      const requested = snapshot;
      ask.disabled = true;
      result.replaceChildren();
      status.textContent = root.dataset.proposalWait;
      const controller = new AbortController();
      const deadline = setTimeout(() => controller.abort(), 45000);
      try {
        const csrf =
          document.cookie
            .split('; ')
            .find((value) => value.startsWith('csrftoken='))
            ?.split('=')[1] || '';
        const response = await fetch('/api/occupation-skills/', {
          method: 'POST',
          credentials: 'same-origin',
          signal: controller.signal,
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
          body: JSON.stringify({
            role: 'employer',
            occupation,
            language: document.documentElement.lang,
            offer,
          }),
        });
        if (!response.ok) throw new Error('unavailable');
        const data = await response.json();
        if (!box.isConnected) return;
        if (requested !== JSON.stringify(context())) {
          status.textContent = root.dataset.proposalStale;
          return;
        }
        snapshot = requested;
        status.textContent = data.proposals.length
          ? root.dataset.proposalReview
          : root.dataset.proposalNone;
        if (data.simulated) node('p', root.dataset.simulation, result);
        const checks = [];
        for (const group of ['skills', 'behaviours', 'technical_details']) {
          const proposals = data.proposals.filter((item) => item.group === group);
          if (!proposals.length) continue;
          const fieldset = node('fieldset', '', result);
          node('legend', root.dataset[group], fieldset);
          for (const item of proposals) {
            const label = node('label', '', fieldset);
            label.className = 'pilot-choice';
            const check = node('input', '', label);
            check.type = 'checkbox';
            check.checked = true;
            node('span', item.label, label).lang = item.language;
            if (item.group === 'technical_details')
              node(
                'p',
                root.dataset[
                  'detail' + item.requirement[0].toUpperCase() + item.requirement.slice(1)
                ],
                fieldset,
              );
            node(
              'p',
              root.dataset[
                item.field === 'description' ? 'proposalDescription' : 'proposalProfile'
              ],
              fieldset,
            );
            node('blockquote', item.quote, fieldset);
            checks.push({ check, item });
          }
        }
        if (!checks.length) return;
        apply = node('button', root.dataset.proposalApply, result);
        apply.type = 'button';
        apply.className = 'btn btn-outline-primary';
        apply.addEventListener('click', () => {
          if (snapshot !== JSON.stringify(context())) {
            invalidate();
            return;
          }
          const proposals = checks.filter(({ check }) => check.checked).map(({ item }) => item);
          const priorities = proposals.filter((item) => item.group !== 'technical_details');
          const details = proposals.filter((item) => item.group === 'technical_details');
          if (
            !proposals.length ||
            !window.meOccupationSkills.applySuggestions(occupation, priorities)
          ) {
            status.textContent = root.dataset.proposalLimit;
          } else if (details.length) {
            window.meJobDetails?.applySuggestions(occupation, details);
          }
        });
      } catch {
        if (box.isConnected) status.textContent = root.dataset.error;
      } finally {
        clearTimeout(deadline);
        ask.disabled = false;
      }
    });
  }
  root.addEventListener('me-skills-rendered', mount);
  for (const target of window.meOccupationSkills?.proposalTargets?.() || [])
    mount({ detail: target });
})();
