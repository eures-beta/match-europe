// Keep the current step below the sticky header; older replies stay above it.
(() => {
  function showCurrentStep() {
    const screen = document.querySelector('.conversation-screen');
    const step = screen?.querySelector('[data-current-step]');
    if (!step) return;

    const header = screen.querySelector('.conversation-header');
    const scrollsInside = ['auto', 'scroll'].includes(getComputedStyle(screen).overflowY);
    screen.style.setProperty(
      '--conversation-viewport-height',
      `${scrollsInside ? screen.clientHeight : window.innerHeight}px`,
    );
    screen.style.setProperty('--conversation-header-height', `${header?.offsetHeight || 0}px`);
    const heading = step.querySelector('h2');
    const target = heading || step;
    if (heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
    target.scrollIntoView({ block: 'start', behavior: 'instant' });
  }

  window.addEventListener('pageshow', () => {
    requestAnimationFrame(() => requestAnimationFrame(showCurrentStep));
  });
})();
