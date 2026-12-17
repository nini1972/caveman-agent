(() => {
  const state = {
    mode: "oracle",
    sessionIds: { oracle: null, council: null },
    roster: [],
    streaming: false,
    searchTimer: null,
    voiceEnabled: true,
    spiritMode: false,
    listening: false,
    recognition: null,
    voiceQueue: [],
    isPlayingVoice: false,
    currentAudio: null,
    currentSpeakingCard: null,
    fireAudioOn: false,
    fireCtx: null,
    fireGain: null,
    fireTimer: null,
  };

  const el = {
    modeOracleBtn: document.getElementById("mode-oracle-btn"),
    modeCouncilBtn: document.getElementById("mode-council-btn"),
    voiceToggleBtn: document.getElementById("voice-toggle-btn"),
    fireAudioBtn: document.getElementById("fire-audio-btn"),
    speakingBar: document.getElementById("speaking-bar"),
    speakingLabel: document.getElementById("speaking-label"),
    skipVoiceBtn: document.getElementById("skip-voice-btn"),
    stopVoiceBtn: document.getElementById("stop-voice-btn"),
    bannerIcon: document.getElementById("banner-icon"),
    bannerTitle: document.getElementById("banner-title"),
    bannerDesc: document.getElementById("banner-desc"),
    statLore: document.getElementById("stat-lore"),
    statVectors: document.getElementById("stat-vectors"),
    statPaintings: document.getElementById("stat-paintings"),
    agentRoster: document.getElementById("agent-roster"),
    activeStatusBadge: document.getElementById("active-status-badge"),
    chatStream: document.getElementById("chat-stream"),
    composerForm: document.getElementById("composer-form"),
    chamberToast: document.getElementById("chamber-toast"),
    composerInput: document.getElementById("composer-input"),
    micBtn: document.getElementById("mic-btn"),
    spiritVoiceBtn: document.getElementById("spirit-voice-btn"),
    sendBtn: document.getElementById("send-btn"),
    newSessionBtn: document.getElementById("new-session-btn"),
    loreSearchInput: document.getElementById("lore-search-input"),
    loreClearBtn: document.getElementById("lore-clear-btn"),
    loreList: document.getElementById("lore-list"),
    toggleCarveBtn: document.getElementById("toggle-carve-btn"),
    compactLoreBtn: document.getElementById("compact-lore-btn"),
    carveForm: document.getElementById("carve-form"),
    carveInput: document.getElementById("carve-input"),
    carveTagsInput: document.getElementById("carve-tags-input"),
    loreFeedback: document.getElementById("lore-feedback"),
    paintForm: document.getElementById("paint-form"),
    paintPromptInput: document.getElementById("paint-prompt-input"),
    paintSubmitBtn: document.getElementById("paint-submit-btn"),
    paintFeedback: document.getElementById("paint-feedback"),
    galleryGrid: document.getElementById("gallery-grid"),
    lightbox: document.getElementById("lightbox"),
    lightboxImg: document.getElementById("lightbox-img"),
    lightboxPrompt: document.getElementById("lightbox-prompt"),
    lightboxTime: document.getElementById("lightbox-time"),
    lightboxClose: document.getElementById("lightbox-close"),
    mobileWallToggle: document.getElementById("mobile-wall-toggle"),
    wallPanel: document.getElementById("wall-panel"),
  };

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderMarkdown(rawText) {
    const escaped = escapeHtml(rawText);
    const codeBlocks = [];
    let processed = escaped.replace(/```(\w*)\n([\s\S]*?)```/g, (_, _lang, code) => {
      const idx = codeBlocks.length;
      codeBlocks.push(`<pre><code>${code}</code></pre>`);
      return `@@CODEBLOCK_${idx}@@`;
    });

    processed = processed
      .replace(/^### (.*)$/gm, "<h4>$1</h4>")
      .replace(/^## (.*)$/gm, "<h3>$1</h3>")
      .replace(/^# (.*)$/gm, "<h2>$1</h2>")
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");

    const lines = processed.split("\n");
    const out = [];
    let inList = false;

    for (const line of lines) {
      const bulletMatch = line.match(/^\s*[-*]\s+(.*)$/);
      if (bulletMatch) {
        if (!inList) {
          out.push("<ul>");
          inList = true;
        }
        out.push(`<li>${bulletMatch[1]}</li>`);
      } else {
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        if (line.trim() === "") {
          out.push("");
        } else if (line.startsWith("<h") || line.startsWith("@@CODEBLOCK_")) {
          out.push(line);
        } else {
          out.push(`<p>${line}</p>`);
        }
      }
    }
    if (inList) out.push("</ul>");

    let html = out.join("\n");
    codeBlocks.forEach((block, idx) => {
      html = html.replace(`@@CODEBLOCK_${idx}@@`, block);
    });
    return html;
  }

  function formatTimestamp(ts) {
    if (!ts) return "Timeless";
    const d = new Date(ts);
    if (Number.isNaN(d.getTime())) return ts;
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function showToast(targetEl, msg, timeoutMs = 4500) {
    targetEl.textContent = msg;
    targetEl.classList.remove("hidden");
    setTimeout(() => {
      targetEl.classList.add("hidden");
    }, timeoutMs);
  }

  let chamberToastTimer = null;
  function showChamberToast(msg, timeoutMs = 5000) {
    if (!el.chamberToast) return;
    clearTimeout(chamberToastTimer);
    el.chamberToast.textContent = msg;
    el.chamberToast.classList.remove("hidden");
    if (timeoutMs > 0) {
      chamberToastTimer = setTimeout(() => {
        el.chamberToast.classList.add("hidden");
      }, timeoutMs);
    }
  }

  // --- VOICE PLAYBACK QUEUE (VOICES AROUND THE CAMPFIRE) ---
  function clearSpeakingHighlight() {
    if (state.currentSpeakingCard) {
      state.currentSpeakingCard.classList.remove("is-speaking");
      state.currentSpeakingCard = null;
    }
  }

  function stopAllVoices() {
    state.voiceQueue = [];
    if (state.currentAudio) {
      state.currentAudio.pause();
      if (state.currentAudio.src && state.currentAudio.src.startsWith("blob:")) {
        URL.revokeObjectURL(state.currentAudio.src);
      }
      state.currentAudio = null;
    }
    state.isPlayingVoice = false;
    clearSpeakingHighlight();
    el.speakingBar.classList.add("hidden");
  }

  function skipCurrentVoice() {
    if (state.currentAudio) {
      state.currentAudio.pause();
      state.currentAudio.dispatchEvent(new Event("ended"));
    }
  }

  function prefetchAudioBlob(text, speaker) {
    return fetch("/api/voice/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, speaker }),
    }).then((res) => {
      if (!res.ok) throw new Error(`TTS HTTP ${res.status}`);
      return res.blob();
    });
  }

  async function processVoiceQueue() {
    if (state.isPlayingVoice || !state.voiceQueue.length) return;
    state.isPlayingVoice = true;

    while (state.voiceQueue.length) {
      const item = state.voiceQueue.shift();
      // Start prefetching next item in background so speakers flow smoothly
      if (state.voiceQueue.length && !state.voiceQueue[0].blobPromise) {
        const nextItem = state.voiceQueue[0];
        nextItem.blobPromise = prefetchAudioBlob(nextItem.text, nextItem.speaker).catch(() => null);
      }

      el.speakingLabel.textContent = `Speaking: ${item.label}`;
      el.speakingBar.classList.remove("hidden");
      clearSpeakingHighlight();
      if (item.cardEl) {
        item.cardEl.classList.add("is-speaking");
        state.currentSpeakingCard = item.cardEl;
      }

      try {
        const blob = item.blobPromise
          ? await item.blobPromise
          : await prefetchAudioBlob(item.text, item.speaker);
        if (!blob) continue;

        const audioUrl = URL.createObjectURL(blob);
        const audio = new Audio(audioUrl);
        state.currentAudio = audio;

        await new Promise((resolve) => {
          const cleanup = () => {
            URL.revokeObjectURL(audioUrl);
            if (state.currentAudio === audio) state.currentAudio = null;
            resolve();
          };
          audio.addEventListener("ended", cleanup, { once: true });
          audio.addEventListener("error", cleanup, { once: true });
          audio.play().catch(cleanup);
        });
      } catch (err) {
        console.warn("Campfire voice error:", err);
      }
    }

    state.isPlayingVoice = false;
    clearSpeakingHighlight();
    el.speakingBar.classList.add("hidden");
  }

  function enqueueVoice({ text, speaker, label, cardEl, immediate = false }) {
    if (!text || !text.trim()) return;
    if (immediate) {
      stopAllVoices();
    }
    const blobPromise = prefetchAudioBlob(text, speaker).catch(() => null);
    state.voiceQueue.push({ text, speaker, label, cardEl, blobPromise });
    processVoiceQueue();
  }

  function attachSpeakButton(headerEl, getTextFn, speaker, label, cardEl) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "speak-card-btn";
    btn.title = `Hear ${label}`;
    btn.textContent = "🔊 Speak";
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const textVal = typeof getTextFn === "function" ? getTextFn() : getTextFn;
      enqueueVoice({ text: textVal, speaker, label, cardEl, immediate: true });
    });
    headerEl.appendChild(btn);
  }

  // --- PROCEDURAL WEB AUDIO CAMPFIRE CRACKLE ---
  function toggleFireAmbience() {
    if (state.fireAudioOn) {
      state.fireAudioOn = false;
      if (state.fireTimer) {
        clearInterval(state.fireTimer);
        state.fireTimer = null;
      }
      if (state.fireCtx) {
        state.fireCtx.close().catch(() => {});
        state.fireCtx = null;
        state.fireGain = null;
      }
      el.fireAudioBtn.textContent = "🔥 Crackle: OFF";
      el.fireAudioBtn.classList.remove("active");
      return;
    }

    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) {
      showToast(el.loreFeedback, "Web Audio is not supported in this browser.");
      return;
    }

    const ctx = new AudioCtx();
    const master = ctx.createGain();
    master.gain.value = 0.09;
    master.connect(ctx.destination);

    // Warm brown-noise hearth rumble
    const bufferSize = ctx.sampleRate * 2;
    const noiseBuffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
    const output = noiseBuffer.getChannelData(0);
    let lastOut = 0;
    for (let i = 0; i < bufferSize; i++) {
      const white = Math.random() * 2 - 1;
      output[i] = (lastOut + 0.02 * white) / 1.02;
      lastOut = output[i];
      output[i] *= 2.4;
    }

    const rumble = ctx.createBufferSource();
    rumble.buffer = noiseBuffer;
    rumble.loop = true;

    const lowpass = ctx.createBiquadFilter();
    lowpass.type = "lowpass";
    lowpass.frequency.value = 260;

    rumble.connect(lowpass);
    lowpass.connect(master);
    rumble.start();

    // Gentle randomized fire crackle pops
    const timer = setInterval(() => {
      if (!state.fireAudioOn || ctx.state !== "running") return;
      if (Math.random() > 0.65) return;

      const popLen = Math.floor(ctx.sampleRate * 0.035);
      const popBuf = ctx.createBuffer(1, popLen, ctx.sampleRate);
      const data = popBuf.getChannelData(0);
      for (let i = 0; i < popLen; i++) {
        data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (popLen * 0.2));
      }

      const src = ctx.createBufferSource();
      src.buffer = popBuf;

      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.value = 1400 + Math.random() * 2400;
      bp.Q.value = 2.5;

      const popGain = ctx.createGain();
      popGain.gain.value = 0.2 + Math.random() * 0.35;

      src.connect(bp);
      bp.connect(popGain);
      popGain.connect(master);
      src.start();
    }, 180);

    state.fireCtx = ctx;
    state.fireGain = master;
    state.fireTimer = timer;
    state.fireAudioOn = true;
    el.fireAudioBtn.textContent = "🔥 Crackle: ON";
    el.fireAudioBtn.classList.add("active");
  }

  // --- MICROPHONE VOICE INPUT ---
  function toggleSpiritMode(forceVal) {
    state.spiritMode = typeof forceVal === "boolean" ? forceVal : !state.spiritMode;
    el.spiritVoiceBtn.classList.toggle("active", state.spiritMode);
  }

  function setupMicrophone() {
    let mediaRecorder = null;
    let mediaStream = null;
    let audioChunks = [];
    let tickTimer = null;
    let autoStopTimer = null;

    const resetMicUi = () => {
      clearInterval(tickTimer);
      clearTimeout(autoStopTimer);
      state.listening = false;
      el.micBtn.classList.remove("listening");
      el.micBtn.textContent = "🎙️";
    };

    const stopRecording = () => {
      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        mediaRecorder.stop();
      }
      if (mediaStream) {
        mediaStream.getTracks().forEach((track) => track.stop());
        mediaStream = null;
      }
      resetMicUi();
    };

    el.micBtn.addEventListener("click", async () => {
      if (state.streaming) return;

      if (state.listening) {
        stopRecording();
        return;
      }

      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
        toggleSpiritMode(true);
        showChamberToast(
          "Mic unavailable in this browser view — open http://127.0.0.1:8000 in Chrome/Edge, or use 👻 Spirit + type!",
          7000
        );
        return;
      }

      stopAllVoices();
      try {
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (err) {
        toggleSpiritMode(true);
        showChamberToast(
          `Mic blocked or unavailable here (${err.name || "Error"}) — open http://127.0.0.1:8000 in Chrome/Edge, or use 👻 Spirit + type!`,
          8000
        );
        return;
      }

      const preferredTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ];
      const chosenMime = preferredTypes.find((t) => MediaRecorder.isTypeSupported(t));
      audioChunks = [];
      mediaRecorder = chosenMime
        ? new MediaRecorder(mediaStream, { mimeType: chosenMime })
        : new MediaRecorder(mediaStream);

      mediaRecorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          audioChunks.push(ev.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const mimeType = mediaRecorder.mimeType || chosenMime || "audio/webm";
        const blob = new Blob(audioChunks, { type: mimeType });
        if (blob.size < 120) {
          showChamberToast("The wind carried only silence — hold/speak a moment longer.", 4500);
          return;
        }

        showChamberToast("✨ Channeling your Spirit Voice to the Cave...", 0);
        try {
          const res = await fetch("/api/voice/transcribe", {
            method: "POST",
            headers: { "Content-Type": mimeType },
            body: blob,
          });
          const data = await res.json();
          if (!res.ok) {
            throw new Error(data.detail || `HTTP ${res.status}`);
          }
          const transcript = (data.text || "").trim();
          if (!transcript) {
            showChamberToast("The wind carried only silence — try speaking closer to the mic.", 5000);
            return;
          }
          el.chamberToast.classList.add("hidden");
          sendMessage(transcript, true);
        } catch (err) {
          showChamberToast(`Spirit Voice failed to cross the mist: ${err.message}`, 6500);
        }
      };

      state.listening = true;
      let seconds = 0;
      el.micBtn.classList.add("listening");
      el.micBtn.textContent = "🔴 0s";
      showChamberToast("🔴 Listening... speak to the fire, then click 🔴 to send!", 0);

      tickTimer = setInterval(() => {
        seconds += 1;
        el.micBtn.textContent = `🔴 ${seconds}s`;
      }, 1000);
      autoStopTimer = setTimeout(() => {
        if (state.listening) stopRecording();
      }, 30000);

      mediaRecorder.start(250);
    });
  }

  function setMode(nextMode) {
    state.mode = nextMode;
    el.modeOracleBtn.classList.toggle("active", nextMode === "oracle");
    el.modeCouncilBtn.classList.toggle("active", nextMode === "council");

    if (nextMode === "council") {
      el.bannerIcon.textContent = "⚡";
      el.bannerTitle.textContent = "Council of Epochs — Live 3-Era Debate";
      el.bannerDesc.textContent =
        "10,000 BC Primal Chief, 2089 AD Neon Tinkerer & Year 10,000 Cosmic Oracle clash in parallel before a Grand Verdict.";
    } else {
      el.bannerIcon.textContent = "🔮";
      el.bannerTitle.textContent = "Oracle & Tribe Dialogue";
      el.bannerDesc.textContent =
        "Speak to the Oracle of Year 10,000. It consults the Tribe Chief, Scout, Compressor & Cave Painter.";
    }
  }

  function renderRoster(agents) {
    state.roster = agents || [];
    el.agentRoster.innerHTML = state.roster
      .map(
        (a) => `
      <div class="agent-card" data-agent="${escapeHtml(a.name)}" data-color="${escapeHtml(a.color)}">
        <div class="agent-icon">${escapeHtml(a.icon)}</div>
        <div class="agent-meta">
          <div class="agent-name-row">
            <span class="agent-title">${escapeHtml(a.title)}</span>
            <span class="agent-era">${escapeHtml(a.era)}</span>
          </div>
          <div class="agent-role">${escapeHtml(a.role)}</div>
        </div>
      </div>`
      )
      .join("");
  }

  function highlightAgent(author) {
    const cards = el.agentRoster.querySelectorAll(".agent-card");
    cards.forEach((card) => {
      card.classList.toggle("active", card.dataset.agent === author);
    });
    if (author) {
      const found = state.roster.find((a) => a.name === author);
      el.activeStatusBadge.textContent = found ? `${found.icon} ${found.title}` : author;
      el.activeStatusBadge.className = "badge badge-live";
    } else {
      el.activeStatusBadge.textContent = "Campfire Calm";
      el.activeStatusBadge.className = "badge badge-idle";
    }
  }

  async function refreshStatus() {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();
      el.statLore.textContent = data.lore_count ?? 0;
      el.statVectors.textContent = data.vector_count ?? 0;
      el.statPaintings.textContent = data.painting_count ?? 0;
      if (!state.roster.length && Array.isArray(data.agents)) {
        renderRoster(data.agents);
      }
    } catch (err) {
      console.error("Failed to fetch status:", err);
    }
  }

  async function loadLore(query = "") {
    try {
      const url = query ? `/api/lore?q=${encodeURIComponent(query)}` : "/api/lore";
      const res = await fetch(url);
      const data = await res.json();
      const entries = data.entries || [];

      if (!entries.length) {
        el.loreList.innerHTML = `<div class="lore-card">No carvings match this query yet.</div>`;
        return;
      }

      el.loreList.innerHTML = entries
        .map((entry) => {
          const isSummary =
            entry.type === "summary" || String(entry.fact || "").startsWith("GREAT SUMMARY");
          const simBadge =
            typeof entry.similarity === "number"
              ? `<span class="similarity-badge">${Math.round(entry.similarity * 100)}% match</span>`
              : "";
          const authorTag = entry.author ? `${escapeHtml(entry.author)} &bull; ` : "";
          return `
            <div class="lore-card ${isSummary ? "summary" : ""}">
              <div class="lore-card-head">
                <span>${authorTag}${escapeHtml(formatTimestamp(entry.timestamp))}</span>
                ${simBadge}
              </div>
              <div>${escapeHtml(entry.fact)}</div>
            </div>
          `;
        })
        .join("");
    } catch (err) {
      el.loreList.innerHTML = `<div class="lore-card">Failed to read cave wall: ${escapeHtml(err.message)}</div>`;
    }
  }

  function renderGallery(paintings) {
    if (!paintings || !paintings.length) {
      el.galleryGrid.innerHTML = `<div class="lore-card">No paintings on the stone yet. Commission one above!</div>`;
      return;
    }

    el.galleryGrid.innerHTML = paintings
      .map(
        (p) => `
      <div class="gallery-card" data-url="${escapeHtml(p.url)}" data-prompt="${escapeHtml(p.prompt)}" data-time="${escapeHtml(p.created_at)}">
        <img src="${escapeHtml(p.url)}" alt="${escapeHtml(p.prompt)}" loading="lazy" />
        <div class="gallery-card-meta">
          <div class="gallery-card-prompt">${escapeHtml(p.prompt)}</div>
          <div class="gallery-card-time">${escapeHtml(formatTimestamp(p.created_at))}</div>
        </div>
      </div>`
      )
      .join("");

    el.galleryGrid.querySelectorAll(".gallery-card").forEach((card) => {
      card.addEventListener("click", () => {
        openLightbox(card.dataset.url, card.dataset.prompt, card.dataset.time);
      });
    });
  }

  async function loadPaintings() {
    try {
      const res = await fetch("/api/paintings");
      const data = await res.json();
      renderGallery(data.paintings || []);
    } catch (err) {
      console.error("Failed to load paintings:", err);
    }
  }

  function openLightbox(url, prompt, time) {
    el.lightboxImg.src = url;
    el.lightboxPrompt.textContent = prompt || "Cave Painting";
    el.lightboxTime.textContent = formatTimestamp(time);
    el.lightbox.classList.remove("hidden");
  }

  function closeLightbox() {
    el.lightbox.classList.add("hidden");
    el.lightboxImg.src = "";
  }

  function createTurnSkeleton(userText, mode, spoken) {
    const welcome = el.chatStream.querySelector(".welcome-tablet");
    if (welcome) welcome.remove();

    const turn = document.createElement("div");
    turn.className = "turn-block";

    const userBubble = document.createElement("div");
    userBubble.className = "user-bubble";
    if (spoken) {
      const badge = document.createElement("div");
      badge.className = "voice-echo-badge";
      badge.textContent = "🎙️ Unseen Spirit Voice Echoing in the Cave";
      userBubble.appendChild(badge);
    }
    const textDiv = document.createElement("div");
    textDiv.textContent = userText;
    userBubble.appendChild(textDiv);
    turn.appendChild(userBubble);

    const trace = document.createElement("div");
    trace.className = "tool-trace";
    turn.appendChild(trace);

    const responseMount = document.createElement("div");
    turn.appendChild(responseMount);

    let councilState = null;
    if (mode === "council") {
      const arena = document.createElement("div");
      arena.className = "council-arena";
      arena.innerHTML = `
        <div class="council-header">
          <span>⚡ THE COUNCIL OF EPOCHS CONVENES</span>
          <span class="badge badge-live" data-council-status>Debating...</span>
        </div>
        <div class="council-columns">
          <div class="epoch-col" data-epoch="primal_chief">
            <div class="epoch-col-head"><span>🦴 Primal Chief</span><span class="epoch-col-era">10,000 BC</span></div>
            <div class="epoch-rounds"></div>
          </div>
          <div class="epoch-col" data-epoch="neon_tinkerer">
            <div class="epoch-col-head"><span>⚡ Neon Tinkerer</span><span class="epoch-col-era">2089 AD</span></div>
            <div class="epoch-rounds"></div>
          </div>
          <div class="epoch-col" data-epoch="cosmic_oracle">
            <div class="epoch-col-head"><span>🌌 Cosmic Oracle</span><span class="epoch-col-era">Year 10,000</span></div>
            <div class="epoch-rounds"></div>
          </div>
        </div>
        <div class="council-critiques"></div>
        <div class="council-verdicts"></div>
      `;
      responseMount.appendChild(arena);
      councilState = {
        arena,
        roundsByEpoch: { primal_chief: 0, neon_tinkerer: 0, cosmic_oracle: 0 },
      };
    }

    el.chatStream.appendChild(turn);
    el.chatStream.scrollTop = el.chatStream.scrollHeight;

    return { turn, trace, responseMount, councilState };
  }

  function appendInlinePainting(container, paintingUrl) {
    if (!paintingUrl) return;
    if (container.querySelector(`img[src="${CSS.escape(paintingUrl)}"]`)) return;
    const box = document.createElement("div");
    box.className = "inline-painting";
    box.innerHTML = `<img src="${escapeHtml(paintingUrl)}" alt="Fresh Cave Painting" />`;
    box.addEventListener("click", () => openLightbox(paintingUrl, "Fresh Cave Wall Painting", ""));
    container.appendChild(box);
  }

  async function sendMessage(text, spokenOverride = null) {
    const trimmed = text.trim();
    if (!trimmed || state.streaming) return;

    const spoken = typeof spokenOverride === "boolean" ? spokenOverride : state.spiritMode;
    if (state.voiceEnabled) {
      stopAllVoices();
    }

    state.streaming = true;
    el.sendBtn.disabled = true;
    const mode = state.mode;
    const { trace, responseMount, councilState } = createTurnSkeleton(trimmed, mode, spoken);

    const activeToolPills = new Map();
    let oracleBubble = null;
    let oracleBubbleBody = null;
    let oracleAccumulated = "";

    const epochLabels = {
      primal_chief: "Primal Chief (10,000 BC)",
      neon_tinkerer: "Neon Tinkerer (2089 AD)",
      cosmic_oracle: "Cosmic Oracle (Year 10,000)",
    };

    try {
      const response = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          mode,
          session_id: state.sessionIds[mode],
          spoken,
        }),
      });

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      const handleSseEvent = (eventName, data) => {
        if (eventName === "session") {
          state.sessionIds[mode] = data.session_id;
        } else if (eventName === "agent_active") {
          highlightAgent(data.author);
        } else if (eventName === "tool_call") {
          const pill = document.createElement("span");
          pill.className = "tool-pill";
          pill.textContent = `⚙ ${data.author}: ${data.tool_name}`;
          trace.appendChild(pill);
          activeToolPills.set(`${data.author}:${data.tool_name}`, pill);
        } else if (eventName === "tool_result") {
          const key = `${data.author}:${data.tool_name}`;
          const pill = activeToolPills.get(key);
          if (pill) {
            pill.classList.add("done");
            pill.textContent = `✓ ${data.tool_name}`;
          }
          if (data.tool_name === "tribe_chief" && data.full_text && mode === "oracle") {
            const chiefCard = document.createElement("div");
            chiefCard.className = "chief-bubble";
            chiefCard.innerHTML = `
              <div class="chief-bubble-header"><span>🔥</span><span>Chief Grog (from the Fire)</span></div>
              <div class="md-body">${renderMarkdown(data.full_text)}</div>
            `;
            attachSpeakButton(
              chiefCard.querySelector(".chief-bubble-header"),
              data.full_text,
              "tribe_chief",
              "Chief Grog (10,000 BC)",
              chiefCard
            );
            responseMount.appendChild(chiefCard);
            if (state.voiceEnabled) {
              enqueueVoice({
                text: data.full_text,
                speaker: "tribe_chief",
                label: "Chief Grog (10,000 BC)",
                cardEl: chiefCard,
              });
            }
          }
          if (data.painting_url) {
            appendInlinePainting(responseMount, data.painting_url);
          }
        } else if (eventName === "agent_message") {
          if (mode === "council" && councilState) {
            const author = data.author;
            if (author in councilState.roundsByEpoch) {
              councilState.roundsByEpoch[author] += 1;
              const roundNum = councilState.roundsByEpoch[author];
              const col = councilState.arena.querySelector(
                `.epoch-col[data-epoch="${author}"] .epoch-rounds`
              );
              const card = document.createElement("div");
              card.className = "epoch-round";
              card.innerHTML = `
                <div class="epoch-round-label" style="display:flex;align-items:center;"><span>Round ${roundNum}</span></div>
                <div class="md-body">${renderMarkdown(data.text)}</div>
              `;
              const label = `${epochLabels[author]} — Round ${roundNum}`;
              attachSpeakButton(
                card.querySelector(".epoch-round-label"),
                data.text,
                author,
                label,
                card
              );
              col.appendChild(card);
              if (state.voiceEnabled) {
                enqueueVoice({ text: data.text, speaker: author, label, cardEl: card });
              }
            } else if (author === "council_moderator") {
              const critiques = councilState.arena.querySelector(".council-critiques");
              const box = document.createElement("div");
              box.className = "council-critique-box";
              box.innerHTML = `
                <div class="council-critique-title" style="display:flex;align-items:center;"><span>⏳ CHRONOS TIMEKEEPER</span></div>
                <div class="md-body">${renderMarkdown(data.text)}</div>
              `;
              attachSpeakButton(
                box.querySelector(".council-critique-title"),
                data.text,
                "council_moderator",
                "Chronos Timekeeper",
                box
              );
              critiques.appendChild(box);
              if (state.voiceEnabled) {
                enqueueVoice({
                  text: data.text,
                  speaker: "council_moderator",
                  label: "Chronos Timekeeper",
                  cardEl: box,
                });
              }
            } else {
              const verdicts = councilState.arena.querySelector(".council-verdicts");
              const box = document.createElement("div");
              box.className = "council-verdict-box";
              box.innerHTML = `
                <div class="council-verdict-title" style="display:flex;align-items:center;"><span>✨ GRAND VERDICT OF THE THREE EPOCHS</span></div>
                <div class="md-body">${renderMarkdown(data.text)}</div>
              `;
              attachSpeakButton(
                box.querySelector(".council-verdict-title"),
                data.text,
                "council_synthesizer",
                "Eternal Council Voice",
                box
              );
              verdicts.appendChild(box);
              if (data.painting_url) appendInlinePainting(box, data.painting_url);
              if (state.voiceEnabled) {
                enqueueVoice({
                  text: data.text,
                  speaker: "council_synthesizer",
                  label: "Eternal Council Voice",
                  cardEl: box,
                });
              }
            }
          } else {
            if (!oracleBubbleBody) {
              oracleBubble = document.createElement("div");
              oracleBubble.className = "agent-bubble";
              oracleBubble.innerHTML = `
                <div class="agent-bubble-header"><span>🔮</span><span>The Oracle &amp; Tribe</span></div>
                <div class="md-body"></div>
              `;
              oracleBubbleBody = oracleBubble.querySelector(".md-body");
              attachSpeakButton(
                oracleBubble.querySelector(".agent-bubble-header"),
                () => oracleAccumulated,
                "oracle",
                "The Oracle (Year 10,000)",
                oracleBubble
              );
              responseMount.appendChild(oracleBubble);
            }
            oracleAccumulated = oracleAccumulated
              ? `${oracleAccumulated}\n\n${data.text}`
              : data.text;
            oracleBubbleBody.innerHTML = renderMarkdown(oracleAccumulated);
            if (data.painting_url) appendInlinePainting(responseMount, data.painting_url);
          }
        } else if (eventName === "error") {
          const errDiv = document.createElement("div");
          errDiv.className = "inline-toast";
          errDiv.textContent = `Spirits interrupted: ${data.message}`;
          responseMount.appendChild(errDiv);
        } else if (eventName === "done") {
          if (councilState) {
            const badge = councilState.arena.querySelector("[data-council-status]");
            if (badge) {
              badge.textContent = "Verdict Forged";
              badge.className = "badge badge-idle";
            }
          }
          if (mode === "oracle" && oracleAccumulated && state.voiceEnabled) {
            enqueueVoice({
              text: oracleAccumulated,
              speaker: "oracle",
              label: "The Oracle (Year 10,000)",
              cardEl: oracleBubble,
            });
          }
          highlightAgent(null);
          refreshStatus();
          loadLore(el.loreSearchInput.value.trim());
          loadPaintings();
        }

        el.chatStream.scrollTop = el.chatStream.scrollHeight;
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";

        for (const frame of frames) {
          if (!frame.trim()) continue;
          let eventName = "message";
          const dataLines = [];
          for (const line of frame.split("\n")) {
            if (line.startsWith("event:")) {
              eventName = line.slice(6).trim();
            } else if (line.startsWith("data:")) {
              dataLines.push(line.slice(5).trim());
            }
          }
          if (dataLines.length) {
            try {
              handleSseEvent(eventName, JSON.parse(dataLines.join("\n")));
            } catch (e) {
              console.warn("Malformed SSE frame:", frame, e);
            }
          }
        }
      }
    } catch (err) {
      const errDiv = document.createElement("div");
      errDiv.className = "inline-toast";
      errDiv.textContent = `Connection to cave lost: ${err.message}`;
      responseMount.appendChild(errDiv);
    } finally {
      state.streaming = false;
      el.sendBtn.disabled = false;
      highlightAgent(null);
    }
  }

  // Event listeners
  el.modeOracleBtn.addEventListener("click", () => setMode("oracle"));
  el.modeCouncilBtn.addEventListener("click", () => setMode("council"));

  el.voiceToggleBtn.addEventListener("click", () => {
    state.voiceEnabled = !state.voiceEnabled;
    el.voiceToggleBtn.textContent = state.voiceEnabled ? "🔊 Voices: ON" : "🔇 Voices: OFF";
    el.voiceToggleBtn.classList.toggle("active", state.voiceEnabled);
    if (!state.voiceEnabled) {
      stopAllVoices();
    }
  });

  el.fireAudioBtn.addEventListener("click", toggleFireAmbience);
  el.skipVoiceBtn.addEventListener("click", skipCurrentVoice);
  el.stopVoiceBtn.addEventListener("click", stopAllVoices);
  el.spiritVoiceBtn.addEventListener("click", () => toggleSpiritMode());

  el.composerForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = el.composerInput.value;
    if (!val.trim() || state.streaming) return;
    el.composerInput.value = "";
    sendMessage(val);
  });

  el.composerInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      el.composerForm.requestSubmit();
    }
  });

  el.newSessionBtn.addEventListener("click", () => {
    stopAllVoices();
    state.sessionIds[state.mode] = null;
    el.chatStream.innerHTML = `
      <div class="welcome-tablet">
        <div class="welcome-glyphs">🪨 &bull; 🔥 &bull; ⚡ &bull; 🌌</div>
        <h3>A Fresh Fire Burns in the Cave</h3>
        <p>Your session memory has been cleared for a new journey, while the permanent Cave Wall remembers all.</p>
      </div>
    `;
  });

  document.querySelectorAll(".ritual-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetMode = btn.dataset.mode || "oracle";
      const isSpoken = btn.dataset.spoken === "true";
      setMode(targetMode);
      sendMessage(btn.dataset.prompt || "", isSpoken);
    });
  });

  document.querySelectorAll(".wall-tab").forEach((tabBtn) => {
    tabBtn.addEventListener("click", () => {
      const target = tabBtn.dataset.tab;
      document.querySelectorAll(".wall-tab").forEach((b) => b.classList.toggle("active", b === tabBtn));
      document.getElementById("tab-chronicle").classList.toggle("active", target === "chronicle");
      document.getElementById("tab-gallery").classList.toggle("active", target === "gallery");
    });
  });

  el.loreSearchInput.addEventListener("input", () => {
    clearTimeout(state.searchTimer);
    state.searchTimer = setTimeout(() => {
      loadLore(el.loreSearchInput.value.trim());
    }, 320);
  });

  el.loreClearBtn.addEventListener("click", () => {
    el.loreSearchInput.value = "";
    loadLore("");
  });

  el.toggleCarveBtn.addEventListener("click", () => {
    el.carveForm.classList.toggle("hidden");
  });

  el.carveForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fact = el.carveInput.value.trim();
    const tags = el.carveTagsInput.value.trim();
    if (!fact) return;
    try {
      const res = await fetch("/api/lore", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fact, tags, author: "echo_of_tomorrow" }),
      });
      const data = await res.json();
      el.carveInput.value = "";
      el.carveTagsInput.value = "";
      el.carveForm.classList.add("hidden");
      showToast(el.loreFeedback, data.message || "Carved into the stone!");
      refreshStatus();
      loadLore(el.loreSearchInput.value.trim());
    } catch (err) {
      showToast(el.loreFeedback, `Failed to carve: ${err.message}`);
    }
  });

  el.compactLoreBtn.addEventListener("click", async () => {
    el.compactLoreBtn.disabled = true;
    showToast(el.loreFeedback, "Tribe Chief & Compressor are meditating on ancient lore...");
    try {
      const res = await fetch("/api/lore/compact", { method: "POST" });
      const data = await res.json();
      showToast(el.loreFeedback, data.message || "Lore compacted.");
      refreshStatus();
      loadLore(el.loreSearchInput.value.trim());
    } catch (err) {
      showToast(el.loreFeedback, `Compaction failed: ${err.message}`);
    } finally {
      el.compactLoreBtn.disabled = false;
    }
  });

  el.paintForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const prompt = el.paintPromptInput.value.trim();
    if (!prompt) return;
    el.paintSubmitBtn.disabled = true;
    showToast(el.paintFeedback, "Mixing red ochre & Gemini starlight...", 12000);
    try {
      const res = await fetch("/api/paintings/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt }),
      });
      const data = await res.json();
      el.paintPromptInput.value = "";
      showToast(el.paintFeedback, data.message || "Masterpiece painted!");
      renderGallery(data.paintings || []);
      refreshStatus();
    } catch (err) {
      showToast(el.paintFeedback, `Painting failed: ${err.message}`);
    } finally {
      el.paintSubmitBtn.disabled = false;
    }
  });

  el.lightboxClose.addEventListener("click", closeLightbox);
  el.lightbox.querySelector(".lightbox-backdrop").addEventListener("click", closeLightbox);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
  });

  if (el.mobileWallToggle && el.wallPanel) {
    el.mobileWallToggle.addEventListener("click", () => {
      el.wallPanel.classList.toggle("mobile-hidden");
    });
  }

  // Initial load
  setMode("oracle");
  setupMicrophone();
  refreshStatus();
  loadLore();
  loadPaintings();
})();
