(() => {
  'use strict';

  const root = document.querySelector('[data-ladybird]');
  if (!root) return;

  const beetle = root.querySelector('.ladybird-beetle');
  const pause = root.querySelector('.ladybird-pause');
  const message = root.querySelector('.ladybird-message');
  const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
  let dismissTimer;

  function setPaused(paused) {
    root.dataset.paused = String(paused);
    pause.hidden = !paused;
    pause.setAttribute('aria-pressed', String(paused));
    pause.setAttribute('aria-label', paused ? pause.dataset.resumeLabel : pause.dataset.pauseLabel);
  }

  beetle.addEventListener('click', () => {
    root.dataset.motionAllowed = 'true';
    setPaused(true);
    window.clearTimeout(dismissTimer);
    message.textContent = message.dataset.message;
    dismissTimer = window.setTimeout(() => {
      message.textContent = '';
      if (!motionPreference.matches || root.dataset.motionAllowed === 'true') setPaused(false);
    }, 1000);
  });

  pause.addEventListener('click', () => {
    root.dataset.motionAllowed = 'true';
    setPaused(false);
    beetle.focus({ preventScroll: true });
  });

  document.addEventListener('visibilitychange', () => {
    root.dataset.background = String(document.hidden);
  });

  function respectMotionPreference() {
    if (motionPreference.matches) {
      root.dataset.motionAllowed = 'false';
      setPaused(true);
    }
  }

  motionPreference.addEventListener('change', respectMotionPreference);
  respectMotionPreference();
  root.dataset.background = String(document.hidden);
  root.hidden = false;
})();
