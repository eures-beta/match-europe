document.querySelectorAll('[data-albert-form]').forEach((form) => {
  const status = form.querySelector('[data-albert-wait]');
  let timer = null;
  form.addEventListener('submit', (event) => {
    if (timer !== null) {
      event.preventDefault();
      return;
    }
    timer = setTimeout(() => {
      status.textContent = status.dataset.slowMessage;
    }, 5000);
  });
  window.addEventListener('pageshow', () => {
    clearTimeout(timer);
    timer = null;
    status.textContent = '';
  });
});
