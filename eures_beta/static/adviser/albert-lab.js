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
  const voiceEngine = get('voice-engine');
  let pocketAudio = null;
  let pocketUrl = null;
  let pocketAbort = null;
  let availableVoices = [];
  const mic = get('mic');
  const synthesis = window.speechSynthesis;
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  const asr = get('asr');
  const whisperSupported = Boolean(
    navigator.mediaDevices &&
    navigator.mediaDevices.getUserMedia &&
    AudioContext &&
    window.AudioWorkletNode,
  );
  let recording = null;
  let whisperSession = null;
  let capturePending = false;
  let transcribing = false;
  let captureGeneration = 0;
  let asrController = null;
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

  function releaseRecording(keepSession = false) {
    const previous = recording;
    recording = null;
    if (previous) {
      clearTimeout(previous.timer);
      previous.node.port.onmessage = null;
    }
    if (whisperSession) {
      // During transcription and spoken replies the microphone track is
      // disabled and no audio is buffered. Reuse an already-authorized
      // device only during the explicitly enabled hands-free session.
      whisperSession.stream.getTracks().forEach((track) => {
        track.enabled = false;
      });
      if (!keepSession) {
        const session = whisperSession;
        whisperSession = null;
        session.source.disconnect();
        session.node.disconnect();
        session.mute.disconnect();
        session.stream.getTracks().forEach((track) => track.stop());
        session.context.close().catch(() => {});
      }
    }
    return previous;
  }

  function cancelPocket() {
    if (pocketAbort) pocketAbort.abort();
    pocketAbort = null;
    if (pocketAudio) {
      pocketAudio.onended = null;
      pocketAudio.onerror = null;
      pocketAudio.pause();
      pocketAudio = null;
    }
    if (pocketUrl) URL.revokeObjectURL(pocketUrl);
    pocketUrl = null;
  }

  function stopVoice(preserveWhisper = false) {
    const active = listening || capturePending || transcribing;
    autoActive = false;
    captureGeneration++;
    capturePending = false;
    transcribing = false;
    if (asrController) asrController.abort();
    asrController = null;
    releaseRecording(preserveWhisper === true && consent.checked && !document.hidden);
    listening = false;
    mic.textContent = d.micOff;
    if (active) status.textContent = d.stopped;
    speechGeneration++;
    cancelPocket();
    if (recognition) recognition.abort();
    if (synthesis) synthesis.cancel();
    controls();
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

  async function speakPocket(text, preview, generation) {
    const controller = new AbortController();
    pocketAbort = controller;
    const timer = setTimeout(() => controller.abort(), 30000);
    status.textContent = d.pocketWorking;
    try {
      const response = await fetch('http://127.0.0.1:55124/synthesize', {
        method: 'POST',
        credentials: 'omit',
        redirect: 'error',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: text.slice(0, 1000) }),
        signal: controller.signal,
      });
      if (!response.ok || !response.headers.get('content-type')?.startsWith('audio/wav'))
        throw new Error('voice');
      const blob = await response.blob();
      if (!blob.size || blob.size > 6000000) throw new Error('voice-size');
      if (generation !== speechGeneration || !consent.checked || document.hidden) return;
      pocketUrl = URL.createObjectURL(blob);
      const player = new Audio(pocketUrl);
      pocketAudio = player;
      player.playbackRate = Number(get('rate').value) || 1.0;
      player.onended = () => {
        if (generation !== speechGeneration) return;
        cancelPocket();
        if (!preview && auto.checked && autoActive && !document.hidden) startListening();
      };
      player.onerror = () => {
        if (generation !== speechGeneration) return;
        cancelPocket();
        autoActive = false;
        releaseRecording();
        status.textContent = d.pocketError;
      };
      status.textContent = 'Pocket TTS · Estelle';
      await player.play();
    } catch (error) {
      if (generation !== speechGeneration) return;
      cancelPocket();
      autoActive = false;
      releaseRecording();
      status.textContent = d.pocketError;
    } finally {
      clearTimeout(timer);
      if (pocketAbort === controller) pocketAbort = null;
    }
  }

  function speak(text, preview = false) {
    if (!preview && !voice.checked) return;
    if (recognition && listening) recognition.abort();
    if (recording) {
      releaseRecording();
      listening = false;
      mic.textContent = d.micOff;
    }
    const generation = ++speechGeneration;
    cancelPocket();
    if (synthesis) synthesis.cancel();
    if (voiceEngine.value === 'pocket' && locale.toLowerCase().startsWith('fr')) {
      void speakPocket(text, preview, generation);
      return;
    }
    if (!synthesis || !window.SpeechSynthesisUtterance) {
      status.textContent = d.speechError;
      return;
    }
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
      if (generation === speechGeneration) {
        autoActive = false;
        releaseRecording();
        status.textContent = d.speechError;
      }
    };
    synthesis.speak(utterance);
  }

  function controls() {
    get('send').disabled = busy || transcribing || capturePending || !enabled;
    get('reset').disabled = busy;
    get('model').disabled = modelLocked || busy;
    mic.disabled =
      busy ||
      transcribing ||
      capturePending ||
      !enabled ||
      (asr.value === 'whisper' ? !whisperSupported : !Recognition);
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
    if (busy || transcribing || capturePending || !enabled || !text || text.length > 1000)
      return false;
    if (history.length >= 46) {
      status.textContent = d.limit;
      return false;
    }
    stopVoice(role === 'candidate' && asr.value === 'whisper' && auto.checked && voice.checked);
    // Resume auto mode only when the user explicitly enabled it.
    autoActive = auto.checked && voice.checked;
    busy = true;
    controls();
    status.textContent = d.wait;
    const proposedHistory = [...history, { role, text }];
    const started = performance.now();
    try {
      const csrf = get('form').querySelector('[name=csrfmiddlewaretoken]').value;
      const payload = {
        fictional: true,
        public_tools: get('public-tools').checked,
        web_tools: get('web-tools').checked,
        model: get('model').value,
        history: proposedHistory,
      };
      const postTurn = (body) =>
        fetch(d.endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
          body: JSON.stringify(body),
          credentials: 'same-origin',
        });
      let response = await postTurn(payload);
      let result = await response.json();
      if (response.ok && result.web_request && result.web_token && payload.web_tools) {
        status.textContent = d.webSearching;
        let evidence = { status: 'unavailable', results: [] };
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 45000);
        try {
          const searchResponse = await fetch('http://127.0.0.1:55125/search', {
            method: 'POST',
            credentials: 'omit',
            redirect: 'error',
            cache: 'no-store',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ queries: result.web_request.queries }),
            signal: controller.signal,
          });
          if (searchResponse.ok) {
            const raw = await searchResponse.text();
            if (raw.length <= 64000) evidence = JSON.parse(raw);
          }
        } catch {
          /* No fabricated fallback if web access is unavailable. */
        } finally {
          clearTimeout(timer);
        }
        response = await postTurn({
          ...payload,
          web_token: result.web_token,
          web_evidence: evidence,
        });
        result = await response.json();
      }
      if (!response.ok) {
        autoActive = false;
        releaseRecording();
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
        get('sources').replaceChildren();
        for (const source of c.sources || []) {
          try {
            const url = new URL(source.url);
            if (
              url.protocol !== 'https:' ||
              url.username ||
              url.password ||
              (c.tool !== 'web_search' &&
                !['cartes.gouv.fr', 'transport.data.gouv.fr', 'jobs.smartrecruiters.com'].includes(
                  url.hostname,
                ))
            )
              continue;
            const entry = document.createElement('li');
            const link = document.createElement('a');
            link.href = url.href;
            link.textContent = source.label;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            entry.append(link);
            get('sources').append(entry);
          } catch {
            /* Invalid source data is not rendered. */
          }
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
      autoActive = false;
      releaseRecording();
      status.textContent = d.error;
      return false;
    } finally {
      busy = false;
      controls();
    }
  }

  // Convert the browser PCM to the documented mono 16 kHz, 16-bit WAV.
  // Averaging each input interval reduces aliasing when downsampling.
  function encodeWav(state) {
    const rate = state.context.sampleRate;
    const total = Math.min(state.frames, Math.floor(rate * 25));
    const inputSamples = new Float32Array(total);
    let offset = 0;
    for (const block of state.blocks) {
      const remaining = Math.min(block.length, total - offset);
      if (remaining <= 0) break;
      inputSamples.set(block.subarray(0, remaining), offset);
      offset += remaining;
    }
    const size = Math.min(16000 * 25, Math.floor((offset * 16000) / rate));
    const data = new ArrayBuffer(44 + size * 2);
    const view = new DataView(data);
    const write = (at, str) => [...str].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
    write(0, 'RIFF');
    view.setUint32(4, data.byteLength - 8, true);
    write(8, 'WAVE');
    write(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, 16000, true);
    view.setUint32(28, 32000, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    write(36, 'data');
    view.setUint32(40, size * 2, true);
    for (let i = 0; i < size; i++) {
      const a = Math.floor((i * rate) / 16000);
      const b = Math.min(offset, Math.max(a + 1, Math.floor(((i + 1) * rate) / 16000)));
      let sum = 0;
      for (let j = a; j < b; j++) sum += inputSamples[j];
      const v = Math.max(-1, Math.min(1, sum / Math.max(1, b - a)));
      view.setInt16(44 + i * 2, v < 0 ? v * 32768 : v * 32767, true);
    }
    return new Blob([data], { type: 'audio/wav' });
  }

  async function finishWhisper() {
    const state = releaseRecording(
      autoActive && auto.checked && voice.checked && consent.checked && !document.hidden,
    );
    listening = false;
    mic.textContent = d.micOff;
    if (!state || !state.heard || state.frames < state.context.sampleRate / 5) {
      autoActive = false;
      releaseRecording();
      status.textContent = d.noSpeech;
      controls();
      return;
    }
    if (!consent.checked || document.hidden) {
      controls();
      return;
    }
    const generation = captureGeneration;
    transcribing = true;
    asrController = new AbortController();
    controls();
    status.textContent = d.transcribing;
    try {
      const wav = encodeWav(state);
      const csrf = get('form').querySelector('[name=csrfmiddlewaretoken]').value;
      const response = await fetch(d.transcribeEndpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'audio/wav', 'X-CSRFToken': csrf, 'X-Lab-Fictional': '1' },
        body: wav,
        credentials: 'same-origin',
        signal: asrController.signal,
      });
      const result = await response.json();
      if (generation !== captureGeneration) return;
      if (!response.ok) {
        autoActive = false;
        releaseRecording();
        status.textContent = result.error + (result.code ? ' (' + result.code + ')' : '');
        return;
      }
      input.value = result.text;
      status.textContent = d.transcribed;
    } catch (error) {
      if (generation === captureGeneration) {
        autoActive = false;
        releaseRecording();
        status.textContent = d.recordError;
      }
      return;
    } finally {
      if (generation === captureGeneration) {
        asrController = null;
        transcribing = false;
        controls();
      }
    }
    if (generation === captureGeneration && autoActive && auto.checked && !document.hidden) {
      const sent = input.value;
      if (await send('candidate', sent)) {
        if (input.value === sent) input.value = '';
      }
    }
  }

  async function startWhisper() {
    if (
      !whisperSupported ||
      busy ||
      listening ||
      capturePending ||
      transcribing ||
      !enabled ||
      document.hidden
    )
      return;
    if (!consent.checked) {
      consent.reportValidity();
      return;
    }
    if (synthesis) synthesis.cancel();
    const generation = ++captureGeneration;
    capturePending = true;
    controls();
    let stream = null;
    let context = null;
    try {
      // No continuous or background recording: one turn per explicit tap
      // or explicitly enabled hands-free restart after spoken reply.
      if (
        whisperSession &&
        whisperSession.stream.getTracks().some((track) => track.readyState !== 'live')
      ) {
        releaseRecording();
      }
      if (!whisperSession) {
        context = new AudioContext();
        await context.resume();
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        stream.getTracks().forEach((track) => {
          track.enabled = false;
        });
        if (generation !== captureGeneration || document.hidden || !consent.checked) {
          stream.getTracks().forEach((track) => track.stop());
          await context.close();
          return;
        }
        await context.audioWorklet.addModule(d.workletUrl);
        if (generation !== captureGeneration || document.hidden || !consent.checked) {
          stream.getTracks().forEach((track) => track.stop());
          await context.close();
          return;
        }
        const source = context.createMediaStreamSource(stream);
        const node = new AudioWorkletNode(context, 'albert-lab-capture');
        const mute = context.createGain();
        mute.gain.value = 0;
        source.connect(node);
        node.connect(mute);
        mute.connect(context.destination);
        whisperSession = { stream, context, source, node, mute };
      } else {
        context = whisperSession.context;
        stream = whisperSession.stream;
        await context.resume();
        if (
          generation !== captureGeneration ||
          document.hidden ||
          !consent.checked ||
          !whisperSession
        )
          return;
      }
      const { node } = whisperSession;
      const state = {
        ...whisperSession,
        blocks: [],
        frames: 0,
        heard: false,
        lastLoud: 0,
        noiseFloor: 0.0015,
      };
      recording = state;
      listening = true;
      capturePending = false;
      mic.textContent = d.micStop;
      status.textContent = d.recording;
      controls();
      node.port.onmessage = ({ data: block }) => {
        if (recording !== state) return;
        state.blocks.push(block);
        state.frames += block.length;
        let sum = 0;
        for (const v of block) sum += v * v;
        const rms = Math.sqrt(sum / block.length);
        const elapsed = state.frames / context.sampleRate;
        // Estimate a quiet floor without raising it during speech.
        // Lower thresholds and a longer pause preserve hesitant answers.
        const threshold = Math.max(0.0045, Math.min(0.015, state.noiseFloor * 2.8));
        if (rms > threshold) {
          state.heard = true;
          state.lastLoud = elapsed;
        } else if (!state.heard) {
          state.noiseFloor = Math.min(0.005, state.noiseFloor * 0.95 + rms * 0.05);
        }
        if (
          elapsed >= 24.9 ||
          (!state.heard && elapsed >= 18) ||
          (autoActive &&
            auto.checked &&
            state.heard &&
            elapsed - state.lastLoud >= 1.7 &&
            elapsed >= 1.0)
        ) {
          finishWhisper();
        }
      };
      stream.getTracks().forEach((track) => {
        track.enabled = true;
      });
      state.timer = setTimeout(() => {
        if (recording === state) finishWhisper();
      }, 26000);
    } catch (error) {
      if (stream) stream.getTracks().forEach((track) => track.stop());
      if (context && context.state !== 'closed') context.close().catch(() => {});
      if (generation === captureGeneration) {
        autoActive = false;
        releaseRecording();
        status.textContent = d.recordError;
      }
    } finally {
      if (generation === captureGeneration) {
        capturePending = false;
        controls();
      }
    }
  }

  function startListening() {
    if (asr.value === 'whisper') {
      startWhisper();
      return;
    }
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
      if (recording) finishWhisper();
      else if (recognition) recognition.stop();
    } else {
      speechGeneration++;
      cancelPocket();
      autoActive = auto.checked && voice.checked;
      startListening();
    }
  });
  get('stop').addEventListener('click', stopVoice);
  voiceEngine.addEventListener('change', () => {
    stopVoice();
    voiceChoice.disabled = voiceEngine.value === 'pocket' || !synthesis;
    if (voiceEngine.value === 'pocket' && get('rate').value === '0.95') get('rate').value = '1.00';
    get('sample').disabled = voiceEngine.value !== 'pocket' && !synthesis;
    get('rate').disabled = false;
  });
  asr.addEventListener('change', () => {
    stopVoice();
    controls();
  });
  get('sample').addEventListener('click', () => {
    if (!consent.checked) {
      consent.reportValidity();
      return;
    }
    stopVoice();
    const sample =
      voiceEngine.value === 'pocket' && locale.toLowerCase().startsWith('fr')
        ? 'Bonjour, on va regarder ensemble les possibilités dans la restauration. Vous cherchez plutôt près de chez vous ?'
        : d.voiceSample;
    speak(sample, true);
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
    if (!auto.checked) {
      autoActive = false;
      if (!recording) releaseRecording();
    }
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) stopVoice();
  });
  window.addEventListener('pagehide', stopVoice);
  reset();
  if (!whisperSupported) status.textContent = d.recordError;
})();
