(() => {
  const panel = document.getElementById('candidate-app');
  if (!panel) return;

  const get = (id) => document.getElementById(id);
  const installStep = get('app-install-step');
  const install = get('app-install');
  const appleHelp = get('app-apple-help');
  const genericHelp = get('app-generic-help');
  const notificationStep = get('app-notification-step');
  const enable = get('app-enable');
  const disable = get('app-disable');
  const status = get('app-status');
  const continueLink = get('app-continue');
  const key = panel.dataset.pushKey;
  const display = window.matchMedia('(display-mode: standalone)');
  const standalone = () => display.matches || navigator.standalone === true;
  const appleMobile =
    /iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  // Device hints adapt presentation only; a narrow desktop is not a phone.
  const mobileDevice =
    appleMobile ||
    /Android|Mobile/.test(navigator.userAgent) ||
    navigator.userAgentData?.mobile === true;
  if (!mobileDevice) return;

  get('app-phone-handoff').hidden = true;
  get('app-mobile-steps').hidden = false;
  const manifest = document.createElement('link');
  manifest.rel = 'manifest';
  manifest.href = panel.dataset.manifestUrl;
  document.head.appendChild(manifest);

  const preference = 'match-europe-app-open-profile';
  try {
    if (standalone() && panel.dataset.launch === '1' && localStorage.getItem(preference) === '1') {
      window.location.replace(continueLink.href);
      return;
    }
  } catch {
    // Lack of local storage must not block setup or open the profile implicitly.
  }

  continueLink.addEventListener('click', () => {
    try {
      if (standalone()) localStorage.setItem(preference, '1');
    } catch {
      // The link remains usable even with browser storage disabled.
    }
  });

  let promptEvent;
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault();
    promptEvent = event;
    if (!standalone()) install.hidden = false;
  });
  install.addEventListener('click', async () => {
    if (!promptEvent) return;
    const event = promptEvent;
    promptEvent = null;
    install.hidden = true;
    try {
      await event.prompt();
    } catch {
      genericHelp.hidden = false;
    }
    // Permission belongs to the installed app; the browser tab remains usable.
  });
  window.addEventListener('appinstalled', () => {
    promptEvent = null;
    install.hidden = true;
  });

  appleHelp.hidden = !appleMobile;
  genericHelp.hidden = appleMobile;

  const secure = window.isSecureContext && 'serviceWorker' in navigator;
  const pushSupported = secure && 'PushManager' in window && 'Notification' in window;
  const registered = secure
    ? navigator.serviceWorker.register(panel.dataset.workerUrl).then(
        () => true,
        () => false,
      )
    : Promise.resolve(false);

  async function activeWorker() {
    if (!(await registered)) throw new Error('registration');
    return navigator.serviceWorker.ready;
  }

  async function send(action, sub) {
    const { endpoint, keys } = sub.toJSON();
    const response = await fetch(panel.dataset.subscriptionUrl, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': panel.querySelector('[name=csrfmiddlewaretoken]').value,
      },
      body: JSON.stringify({ action, endpoint, ...(action === 'enable' ? { keys } : {}) }),
    });
    if (!response.ok || response.redirected) throw new Error('subscription');
    return response.json();
  }

  function showState(enabled, message = '') {
    enable.hidden = enabled || !key || Notification.permission === 'denied';
    disable.hidden = !enabled;
    status.textContent = message;
  }

  async function openSettings() {
    installStep.hidden = standalone();
    notificationStep.hidden = !standalone();
    if (!standalone()) return;
    if (!pushSupported) {
      get('app-no-push').hidden = false;
      return;
    }
    get('app-no-push').hidden = Boolean(key);
    showState(false, Notification.permission === 'denied' ? panel.dataset.denied : '');
    try {
      const worker = await activeWorker();
      const sub = await worker.pushManager.getSubscription();
      if (sub && (await send('status', sub)).enabled) {
        showState(
          true,
          Notification.permission === 'granted' ? panel.dataset.enabled : panel.dataset.denied,
        );
      }
    } catch {
      status.textContent = panel.dataset.error;
    }
  }

  enable.addEventListener('click', async () => {
    if (!standalone() || !pushSupported || !key) return;
    enable.disabled = true;
    try {
      // Ask synchronously from this explicit click; Safari requires user activation.
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') {
        showState(false, permission === 'denied' ? panel.dataset.denied : panel.dataset.disabled);
        return;
      }
      const worker = await activeWorker();
      let sub = await worker.pushManager.getSubscription();
      if (!sub) {
        const encoded = key.replace(/-/g, '+').replace(/_/g, '/');
        const publicKey = Uint8Array.from(atob(encoded), (char) => char.charCodeAt(0));
        sub = await worker.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: publicKey,
        });
      }
      await send('enable', sub);
      showState(true, panel.dataset.enabled);
    } catch {
      // If the server commit was uncertain, keep both sides reconcilable on retry.
      // An existing browser subscription alone never counts as a server opt-in.
      status.textContent = panel.dataset.error;
    } finally {
      enable.disabled = false;
    }
  });

  disable.addEventListener('click', async () => {
    disable.disabled = true;
    try {
      const worker = await activeWorker();
      const sub = await worker.pushManager.getSubscription();
      if (sub && (await send('status', sub)).enabled) {
        await send('disable', sub);
        // Server deletion is definitive even if the device cleanup is unavailable.
        await sub.unsubscribe().catch(() => false);
      }
      showState(false, panel.dataset.disabled);
    } catch {
      status.textContent = panel.dataset.error;
    } finally {
      disable.disabled = false;
    }
  });

  display.addEventListener('change', openSettings);
  openSettings();
})();
