(() => {
  const root = document.getElementById('albert-lab');
  if (!root) return;
  const get = (id) => document.getElementById('lab-' + id);
  const d = root.dataset;
  const chat = get('chat');
  const input = get('input');
  const status = get('status');
  const consent = get('consent');
  const voice = get('voice');
  const auto = get('auto');
  const voiceChoice = get('voice-choice');
  let availableVoices = [];
  const mic = get('mic');
  const synthesis = window.speechSynthesis;
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let history = [];
  let busy = false;
  let draft = '';
  let approved = false;
  let listening = false;
  let speechGeneration = 0;
  let autoActive = false;
  let modelLocked = false;
  const enabled = d.available === 'true';
  const locale = document.documentElement.lang || 'fr';
  const speechLocale = { fr: 'fr-FR', en: 'en-GB', de: 'de-DE' }[locale] || locale;

  function append(role, text, record = true) {
    if (record) history.push({ role, text });
    const bubble = document.createElement('article');
    bubble.className =
      'lab-turn rounded border p-2 ' +
      (role === 'candidate' ? 'lab-turn-candidate bg-body-tertiary' : '');
    const label = document.createElement('strong');
    label.className = 'd-block small mb-1';
    label.textContent = d[role] || role;
    const message = document.createElement('div');
    message.textContent = text;
    bubble.append(label, message);
    chat.append(bubble);
    chat.scrollTop = chat.scrollHeight;
  }

  function stopVoice() {
    autoActive = false;
    speechGeneration++;
    if (recognition) recognition.abort();
    if (synthesis) synthesis.cancel();
  }

  function voiceQuality(v) {
    // Voice names vary by OS; this is a preference, not a quality guarantee.
    return (
      (v.localService ? 100 : 0) +
      (/premium|enhanced|natural|neural|amélior|siri/i.test(v.name) ? 20 : 0) +
      (v.lang === speechLocale ? 5 : 0) +
      (v.default ? 1 : 0)
    );
  }

  function refreshVoices() {
    if (!synthesis) return;
    const previous = voiceChoice.value;
    availableVoices = synthesis
      .getVoices()
      .filter((v) => v.lang.toLowerCase().split(/[-_]/)[0] === locale.toLowerCase().split('-')[0])
      .sort((a, b) => voiceQuality(b) - voiceQuality(a));
    const automatic = document.createElement('option');
    automatic.value = '';
    automatic.textContent = d.voiceDefault;
    voiceChoice.replaceChildren(automatic);
    for (const v of availableVoices) {
      const option = document.createElement('option');
      option.value = v.voiceURI;
      option.textContent = v.name + ' · ' + (v.localService ? d.voiceLocal : d.voiceOnline);
      voiceChoice.append(option);
    }
    if (availableVoices.some((v) => v.voiceURI === previous)) voiceChoice.value = previous;
  }

  function speak(text, preview = false) {
    if (!preview && !voice.checked) return;
    if (!synthesis || !window.SpeechSynthesisUtterance) {
      status.textContent = d.speechError;
      return;
    }
    if (recognition && listening) recognition.abort();
    const generation = ++speechGeneration;
    synthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = speechLocale;
    refreshVoices();
    const chosen = availableVoices.find((v) => v.voiceURI === voiceChoice.value);
    const local = availableVoices.find((v) => v.localService);
    // Remote voices are selectable, but never preferred automatically over local.
    if (chosen || local) utterance.voice = chosen || local;
    utterance.rate = Number(get('rate').value) || 0.95;
    utterance.onend = () => {
      if (
        !preview &&
        generation === speechGeneration &&
        auto.checked &&
        autoActive &&
        !document.hidden
      ) {
        startListening();
      }
    };
    utterance.onerror = () => {
      if (generation === speechGeneration) status.textContent = d.speechError;
    };
    synthesis.speak(utterance);
  }

  function controls() {
    get('send').disabled = busy || !enabled;
    get('reset').disabled = busy;
    get('model').disabled = modelLocked || busy;
    mic.disabled = busy || !enabled || !Recognition;
    get('approve').disabled = busy || !draft || !consent.checked;
    get('reply').querySelector('button').disabled = busy || !approved || !consent.checked;
  }

  function reset() {
    stopVoice();
    history = [];
    modelLocked = false;
    approved = false;
    draft = '';
    get('employer').hidden = true;
    get('context').hidden = true;
    get('facts').replaceChildren();
    get('reply').hidden = true;
    get('approve').hidden = false;
    chat.replaceChildren();
    input.value = '';
    get('employer-input').value = '';
    status.textContent = '';
    append('assistant', d.greeting);
    controls();
  }

  async function send(role, text) {
    text = text.trim();
    if (!consent.checked) {
      consent.reportValidity();
      return false;
    }
    if (busy || !enabled || !text || text.length > 1000) return false;
    if (history.length >= 46) {
      status.textContent = d.limit;
      return false;
    }
    stopVoice();
    // Resume auto mode only when the user explicitly enabled it.
    autoActive = auto.checked && voice.checked;
    busy = true;
    controls();
    status.textContent = d.wait;
    const proposedHistory = [...history, { role, text }];
    const started = performance.now();
    try {
      const csrf = get('form').querySelector('[name=csrfmiddlewaretoken]').value;
      const response = await fetch(d.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          fictional: true,
          model: get('model').value,
          history: proposedHistory,
        }),
        credentials: 'same-origin',
      });
      const result = await response.json();
      if (!response.ok) {
        status.textContent = result.error + (result.code ? ' (' + result.code + ')' : '');
        return false;
      }
      append(role, text);
      append('assistant', result.reply);
      if (result.context) {
        const c = result.context;
        const toolName = c.tool
          ? d['tool' + c.tool[0].toUpperCase() + c.tool.slice(1)]
          : d.toolNone;
        get('tool').textContent = d.toolLabel + ': ' + (toolName || d.toolNone);
        const facts = [...new Set(Object.values(c.facts || {}))];
        get('memory').textContent = d.memoryLabel + ' (' + facts.length + ')';
        get('facts').replaceChildren();
        for (const fact of facts) {
          const entry = document.createElement('li');
          entry.textContent = fact;
          get('facts').append(entry);
        }
        get('context').hidden = false;
      }
      modelLocked = true;
      status.textContent =
        d.time + ': ' + ((performance.now() - started) / 1000).toFixed(1) + ' · ' + result.model;
      if (result.employer_draft) {
        draft = result.employer_draft;
        approved = false;
        get('draft').textContent = draft;
        get('employer').hidden = false;
        get('approve').hidden = false;
        get('reply').hidden = true;
      }
      speak(result.reply);
      return true;
    } catch (error) {
      status.textContent = d.error;
      return false;
    } finally {
      busy = false;
      controls();
    }
  }

  function startListening() {
    if (!Recognition || busy || listening || !enabled || document.hidden) return;
    if (!consent.checked) {
      consent.reportValidity();
      return;
    }
    if (synthesis) synthesis.cancel();
    recognition = new Recognition();
    recognition.lang = speechLocale;
    recognition.interimResults = true;
    recognition.continuous = false;
    let finalText = '';
    recognition.onstart = () => {
      listening = true;
      mic.textContent = d.micStop;
      status.textContent = d.micOn;
    };
    recognition.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const value = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += value;
        else interim += value;
      }
      input.value = (finalText + interim).slice(0, 1000);
    };
    recognition.onerror = (event) => {
      if (event.error !== 'aborted') {
        autoActive = false;
        status.textContent = d.micError;
      }
    };
    recognition.onend = () => {
      listening = false;
      mic.textContent = d.micOff;
      recognition = null;
      if (finalText.trim() && autoActive && auto.checked) {
        const sent = input.value;
        send('candidate', sent).then((ok) => {
          if (ok && input.value === sent) input.value = '';
        });
      }
    };
    try {
      recognition.start();
    } catch (error) {
      status.textContent = d.micError;
      recognition = null;
    }
  }

  get('form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const text = input.value;
    if (await send('candidate', text)) input.value = '';
  });
  get('approve').addEventListener('click', () => {
    if (!draft || !consent.checked || busy || history.length >= 46) return;
    stopVoice();
    append('draft', draft);
    approved = true;
    get('approve').hidden = true;
    get('reply').hidden = false;
    controls();
    get('employer-input').focus();
  });
  get('reply').addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!approved) return;
    const employerInput = get('employer-input');
    if (await send('employer', employerInput.value)) {
      employerInput.value = '';
    }
  });
  mic.addEventListener('click', () => {
    if (listening) {
      recognition.stop();
    } else {
      autoActive = auto.checked && voice.checked;
      startListening();
    }
  });
  get('stop').addEventListener('click', stopVoice);
  get('sample').addEventListener('click', () => {
    if (!consent.checked) {
      consent.reportValidity();
      return;
    }
    stopVoice();
    speak(d.voiceSample, true);
  });
  if (synthesis && window.SpeechSynthesisUtterance) {
    refreshVoices();
    synthesis.addEventListener('voiceschanged', refreshVoices);
  } else {
    voiceChoice.disabled = true;
    get('rate').disabled = true;
    get('sample').disabled = true;
  }
  get('reset').addEventListener('click', reset);
  consent.addEventListener('change', () => {
    if (!consent.checked) stopVoice();
    controls();
  });
  voice.addEventListener('change', () => {
    if (!voice.checked) stopVoice();
    else if (history.length === 1 && consent.checked) speak(d.greeting);
  });
  auto.addEventListener('change', () => {
    if (!auto.checked) autoActive = false;
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) stopVoice();
  });
  window.addEventListener('pagehide', stopVoice);
  reset();
  if (!Recognition) status.textContent = d.micError;
})();
