(() => {
  'use strict';

  const root = document.querySelector('[data-ladybird]');
  if (!root) return;

  const beetle = root.querySelector('.ladybird-beetle');
  const pause = root.querySelector('.ladybird-pause');
  const message = root.querySelector('.ladybird-message');
  let dismissTimer;

  beetle.addEventListener('click', () => {
    root.dataset.paused = 'true';
    pause.hidden = false;
    pause.setAttribute('aria-pressed', 'true');
    pause.setAttribute('aria-label', pause.dataset.resumeLabel);
    window.clearTimeout(dismissTimer);
    message.textContent = message.dataset.message;
    dismissTimer = window.setTimeout(() => {
      message.textContent = '';
    }, 1000);
  });

  pause.addEventListener('click', () => {
    const paused = pause.getAttribute('aria-pressed') !== 'true';
    pause.setAttribute('aria-pressed', String(paused));
    pause.setAttribute('aria-label', paused ? pause.dataset.resumeLabel : pause.dataset.pauseLabel);
    root.dataset.paused = String(paused);
    pause.hidden = !paused;
    if (!paused) beetle.focus({ preventScroll: true });
  });

  document.addEventListener('visibilitychange', () => {
    root.dataset.background = String(document.hidden);
  });

  root.dataset.background = String(document.hidden);
  root.hidden = false;
})();
