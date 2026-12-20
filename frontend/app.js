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
    attachedRelic: null,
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
    statRelics: document.getElementById("stat-relics"),
    agentRoster: document.getElementById("agent-roster"),
    activeStatusBadge: document.getElementById("active-status-badge"),
    chamber: document.querySelector(".chamber"),
    chatStream: document.getElementById("chat-stream"),
    composerForm: document.getElementById("composer-form"),
    chamberToast: document.getElementById("chamber-toast"),
    attachedRelicBar: document.getElementById("attached-relic-bar"),
    attachBtn: document.getElementById("attach-btn"),
    relicFileInput: document.getElementById("relic-file-input"),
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
    indexPaintingsBtn: document.getElementById("index-paintings-btn"),
    paintFeedback: document.getElementById("paint-feedback"),
    galleryGrid: document.getElementById("gallery-grid"),
    vaultUploadBtn: document.getElementById("vault-upload-btn"),
    relicFeedback: document.getElementById("relic-feedback"),
    relicsGrid: document.getElementById("relics-grid"),
    dreamCycleBtn: document.getElementById("dream-cycle-btn"),
    runDreamBtn: document.getElementById("run-dream-btn"),
    dreamFeedback: document.getElementById("dream-feedback"),
    dreamsList: document.getElementById("dreams-list"),
    prophecyBanner: document.getElementById("prophecy-banner"),
    lightbox: document.getElementById("lightbox"),
    lightboxImg: document.getElementById("lightbox-img"),
    lightboxPrompt: document.getElementById("lightbox-prompt"),
    lightboxTime: document.getElementById("lightbox-time"),
    lightboxAskBtn: document.getElementById("lightbox-ask-btn"),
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

  function splitSpeechChunks(rawText, maxChars = 900) {
    const clean = String(rawText || "")
      .replace(/```[\s\S]*?```/g, " the runes of logic ")
      .replace(/https?:\/\/\S+/g, "")
      .replace(/\/paintings\/\S+/g, "")
      .replace(/\s+\n/g, "\n")
      .trim();
    if (!clean) return [];

    const paragraphs = clean
      .split(/\n{2,}/)
      .map((p) => p.replace(/\s+/g, " ").trim())
      .filter(Boolean);

    const chunks = [];
    let current = "";
    const pushCurrent = () => {
      if (current.trim()) {
        chunks.push(current.trim());
        current = "";
      }
    };

    for (const para of paragraphs) {
      if (para.length <= maxChars) {
        if (current && current.length + 1 + para.length > maxChars) {
          pushCurrent();
        }
        current = current ? `${current} ${para}` : para;
      } else {
        pushCurrent();
        const sentences = para.match(/[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$/g) || [para];
        for (const sent of sentences) {
          const s = sent.trim();
          if (!s) continue;
          if (current && current.length + 1 + s.length > maxChars) {
            pushCurrent();
          }
          if (s.length > maxChars) {
            pushCurrent();
            for (let i = 0; i < s.length; i += maxChars) {
              chunks.push(s.slice(i, i + maxChars).trim());
            }
          } else {
            current = current ? `${current} ${s}` : s;
          }
        }
      }
    }
    pushCurrent();
    return chunks;
  }

  function enqueueVoice({ text, speaker, label, cardEl, immediate = false }) {
    const chunks = splitSpeechChunks(text, 900);
    if (!chunks.length) return;
    if (immediate) {
      stopAllVoices();
    }
    const wasIdle = state.voiceQueue.length === 0 && !state.isPlayingVoice;
    chunks.forEach((chunkText, idx) => {
      const partLabel = chunks.length > 1 ? `${label} (${idx + 1}/${chunks.length})` : label;
      const shouldPrefetchNow = idx === 0 && wasIdle;
      const blobPromise = shouldPrefetchNow
        ? prefetchAudioBlob(chunkText, speaker).catch(() => null)
        : null;
      state.voiceQueue.push({
        text: chunkText,
        speaker,
        label: partLabel,
        cardEl,
        blobPromise,
      });
    });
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
      if (el.statRelics) el.statRelics.textContent = data.relic_count ?? 0;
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
          const hasImageThumb =
            entry.url &&
            (entry.kind === "image" ||
              entry.type === "painting" ||
              /\.(png|jpe?g|webp|gif)$/i.test(entry.url));
          const thumbHtml = hasImageThumb
            ? `<img class="lore-thumb" src="${escapeHtml(entry.url)}" alt="${escapeHtml(entry.title || "Cave Vision")}" data-title="${escapeHtml(entry.title || entry.fact)}" data-time="${escapeHtml(entry.timestamp)}" loading="lazy" />`
            : "";
          return `
            <div class="lore-card ${isSummary ? "summary" : ""}">
              <div class="lore-card-head">
                <span>${authorTag}${escapeHtml(formatTimestamp(entry.timestamp))}</span>
                ${simBadge}
              </div>
              <div>${escapeHtml(entry.fact)}</div>
              ${thumbHtml}
            </div>
          `;
        })
        .join("");
      el.loreList.querySelectorAll(".lore-thumb").forEach((img) => {
        img.addEventListener("click", () => {
          openLightbox(img.getAttribute("src"), img.dataset.title, img.dataset.time);
        });
      });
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
      <div class="gallery-card" data-url="${escapeHtml(p.url)}" data-prompt="${escapeHtml(p.title ? p.title + ' — ' + p.prompt : p.prompt)}" data-time="${escapeHtml(p.created_at)}">
        <img src="${escapeHtml(p.url)}" alt="${escapeHtml(p.prompt)}" loading="lazy" />
        <div class="gallery-card-meta">
          <div class="gallery-card-prompt">${escapeHtml(p.title || p.prompt)}</div>
          ${p.caveman_impression ? `<div class="relic-card-impression">${escapeHtml(p.caveman_impression)}</div>` : ""}
          <div class="gallery-card-time">${escapeHtml(formatTimestamp(p.created_at))}${p.visual_indexed ? " &bull; 👁️ Indexed" : ""}</div>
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

  let lightboxRelic = null;
  function openLightbox(url, prompt, time, relicObj = null) {
    lightboxRelic = relicObj;
    el.lightboxImg.src = url;
    el.lightboxPrompt.textContent = prompt || "Cave Painting";
    el.lightboxTime.textContent = formatTimestamp(time);
    if (el.lightboxAskBtn) {
      el.lightboxAskBtn.classList.toggle("hidden", !relicObj);
    }
    el.lightbox.classList.remove("hidden");
  }

  function closeLightbox() {
    lightboxRelic = null;
    el.lightbox.classList.add("hidden");
    el.lightboxImg.src = "";
    if (el.lightboxAskBtn) {
      el.lightboxAskBtn.classList.add("hidden");
    }
  }

  function setAttachedRelic(relic) {
    state.attachedRelic = relic || null;
    if (!el.attachedRelicBar) return;
    if (!relic) {
      el.attachedRelicBar.classList.add("hidden");
      el.attachedRelicBar.innerHTML = "";
      return;
    }
    const thumb =
      relic.kind === "image"
        ? `<img class="attached-relic-thumb" src="${escapeHtml(relic.url)}" alt="${escapeHtml(relic.title)}" />`
        : `<span>📄</span>`;
    el.attachedRelicBar.innerHTML = `
      ${thumb}
      <div style="min-width:0;flex:1;">
        <strong>${escapeHtml(relic.title)}</strong>
        <span style="opacity:0.75;"> (${escapeHtml(relic.original_name)})</span>
      </div>
      <button id="clear-attached-relic-btn" class="ghost-btn small" type="button" title="Detach relic">✕</button>
    `;
    el.attachedRelicBar.classList.remove("hidden");
    const clearBtn = document.getElementById("clear-attached-relic-btn");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => setAttachedRelic(null));
    }
  }

  function renderRelics(relics) {
    if (!el.relicsGrid) return;
    if (!relics || !relics.length) {
      el.relicsGrid.innerHTML = `<div class="lore-card">No multimodal relics yet. Drop an image, diagram, or PDF into the cave!</div>`;
      return;
    }

    el.relicsGrid.innerHTML = relics
      .map((r) => {
        const media =
          r.kind === "image"
            ? `<img class="relic-card-thumb" src="${escapeHtml(r.url)}" alt="${escapeHtml(r.title)}" data-url="${escapeHtml(r.url)}" data-title="${escapeHtml(r.title)}" data-time="${escapeHtml(r.created_at)}" loading="lazy" />`
            : `<div class="relic-doc-banner"><span>📄</span><span>${escapeHtml(r.original_name)} (${escapeHtml(r.kind.toUpperCase())})</span></div>`;
        return `
          <div class="relic-card" data-relic-id="${escapeHtml(r.id)}">
            ${media}
            <div class="relic-card-body">
              <div class="relic-card-title">${escapeHtml(r.title)}</div>
              <div class="relic-card-summary">${escapeHtml(r.visual_summary)}</div>
              <div class="relic-card-impression">"${escapeHtml(r.caveman_impression)}"</div>
              <div class="relic-card-actions">
                <button class="action-pill relic-ask-btn" type="button" data-id="${escapeHtml(r.id)}">🔮 Ask Cave</button>
                <button class="action-pill accent relic-repaint-btn" type="button" data-id="${escapeHtml(r.id)}">🎨 Repaint</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");

    el.relicsGrid.querySelectorAll(".relic-card-thumb").forEach((img) => {
      img.addEventListener("click", () => {
        const card = img.closest(".relic-card");
        const found = card ? relics.find((x) => x.id === card.dataset.relicId) : null;
        openLightbox(img.dataset.url, img.dataset.title, img.dataset.time, found || null);
      });
    });

    el.relicsGrid.querySelectorAll(".relic-ask-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = relics.find((x) => x.id === btn.dataset.id);
        if (found) {
          setAttachedRelic(found);
          el.composerInput.focus();
          showChamberToast(`📎 Attached '${found.title}' — ask the Oracle or Council anything about it!`, 4500);
        }
      });
    });

    el.relicsGrid.querySelectorAll(".relic-repaint-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const found = relics.find((x) => x.id === btn.dataset.id);
        if (!found) return;
        btn.disabled = true;
        showToast(el.relicFeedback, `Repainting '${found.title}' in prehistoric ochre...`, 12000);
        try {
          const res = await fetch("/api/paintings/generate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              prompt: `Prehistoric caveman reinterpretation of '${found.title}': ${found.visual_summary}`,
            }),
          });
          const data = await res.json();
          showToast(el.relicFeedback, data.message || "Repainted onto the Cave Wall!");
          renderGallery(data.paintings || []);
          refreshStatus();
          loadLore(el.loreSearchInput.value.trim());
        } catch (err) {
          showToast(el.relicFeedback, `Repaint failed: ${err.message}`);
        } finally {
          btn.disabled = false;
        }
      });
    });
  }

  async function loadRelics() {
    try {
      const res = await fetch("/api/relics");
      const data = await res.json();
      renderRelics(data.relics || []);
    } catch (err) {
      console.error("Failed to load relics:", err);
    }
  }

  async function uploadRelicFile(file, attachToComposer = true) {
    if (!file) return;
    showChamberToast(`👁️ Cave spirits inspecting '${file.name}'...`, 0);
    try {
      const res = await fetch("/api/relics/upload", {
        method: "POST",
        headers: {
          "Content-Type": file.type || "application/octet-stream",
          "X-Filename": encodeURIComponent(file.name || "artifact.png"),
        },
        body: file,
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      const relic = data.relic;
      if (attachToComposer) {
        setAttachedRelic(relic);
      }
      showChamberToast(
        `✨ Remembered '${relic.title}'! Chief Grog says: "${relic.caveman_impression}"`,
        7000
      );
      refreshStatus();
      loadLore(el.loreSearchInput.value.trim());
      loadRelics();
    } catch (err) {
      showChamberToast(`Failed to read relic: ${err.message}`, 6500);
    }
  }

  function createTurnSkeleton(userText, mode, spoken, relic = null) {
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
    if (relic) {
      const preview = document.createElement("div");
      preview.className = "user-relic-preview";
      preview.innerHTML =
        relic.kind === "image"
          ? `<img src="${escapeHtml(relic.url)}" alt="${escapeHtml(relic.title)}" />`
          : `<span class="voice-echo-badge">📄 ${escapeHtml(relic.title)}</span>`;
      userBubble.appendChild(preview);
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
    box.innerHTML = `<div class="inline-media-label">🎨 Prehistoric Cave Painting</div><img src="${escapeHtml(paintingUrl)}" alt="Fresh Cave Painting" />`;
    box.addEventListener("click", () => openLightbox(paintingUrl, "Fresh Cave Wall Painting", ""));
    container.appendChild(box);
  }

  function appendInlineChart(container, chartUrl) {
    if (!chartUrl) return;
    if (container.querySelector(`img[src="${CSS.escape(chartUrl)}"]`)) return;
    const box = document.createElement("div");
    box.className = "inline-painting";
    box.style.borderColor = "rgba(56, 189, 248, 0.45)";
    box.innerHTML = `<div class="inline-media-label">📊 Oracle Data Chart</div><img src="${escapeHtml(chartUrl)}" alt="Oracle Data Chart" />`;
    box.addEventListener("click", () => openLightbox(chartUrl, "Oracle Data Chart (Runes of Logic)", ""));
    container.appendChild(box);
  }

  async function sendMessage(text, spokenOverride = null) {
    const trimmed = text.trim();
    if (!trimmed || state.streaming) return;

    const spoken = typeof spokenOverride === "boolean" ? spokenOverride : state.spiritMode;
    const attachedRelic = state.attachedRelic;
    setAttachedRelic(null);

    if (state.voiceEnabled) {
      stopAllVoices();
    }

    state.streaming = true;
    el.sendBtn.disabled = true;
    const mode = state.mode;
    const { trace, responseMount, councilState } = createTurnSkeleton(
      trimmed,
      mode,
      spoken,
      attachedRelic
    );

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
          relic_id: attachedRelic ? attachedRelic.id : null,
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
          if (data.chart_url) {
            appendInlineChart(responseMount, data.chart_url);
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
            if (data.chart_url) appendInlineChart(responseMount, data.chart_url);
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

  function switchWallTab(target) {
    document.querySelectorAll(".wall-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === target);
    });
    document.getElementById("tab-chronicle").classList.toggle("active", target === "chronicle");
    document.getElementById("tab-gallery").classList.toggle("active", target === "gallery");
    document.getElementById("tab-relics").classList.toggle("active", target === "relics");
    const dreamsTab = document.getElementById("tab-dreams");
    if (dreamsTab) dreamsTab.classList.toggle("active", target === "dreams");
  }

  function renderProphecyBanner(dream) {
    if (!el.prophecyBanner) return;
    if (!dream) {
      el.prophecyBanner.classList.add("hidden");
      el.prophecyBanner.innerHTML = "";
      return;
    }
    const thumb = dream.painting_url
      ? `<img class="prophecy-banner-thumb" src="${escapeHtml(dream.painting_url)}" alt="${escapeHtml(dream.era_title)}" />`
      : `<span style="font-size:1.4rem;">🌙</span>`;
    el.prophecyBanner.innerHTML = `
      ${thumb}
      <div class="prophecy-banner-body">
        <div class="prophecy-banner-title">🌙 While you slept, the Tribe forged Era ${escapeHtml(dream.roman)}: ${escapeHtml(dream.era_title)}</div>
        <div class="prophecy-banner-quote">"${escapeHtml(dream.prophecy)}"</div>
      </div>
      <button id="open-dream-tab-btn" class="action-pill accent" type="button" style="flex:0 0 auto;">Read</button>
      <button id="dismiss-dream-btn" class="ghost-btn small" type="button" title="Mark prophecy seen">✓</button>
    `;
    el.prophecyBanner.classList.remove("hidden");

    const img = el.prophecyBanner.querySelector(".prophecy-banner-thumb");
    if (img) {
      img.addEventListener("click", () => {
        openLightbox(dream.painting_url, `Era ${dream.roman}: ${dream.era_title} — ${dream.prophecy}`, dream.created_at);
      });
    }
    const openBtn = document.getElementById("open-dream-tab-btn");
    if (openBtn) {
      openBtn.addEventListener("click", () => switchWallTab("dreams"));
    }
    const dismissBtn = document.getElementById("dismiss-dream-btn");
    if (dismissBtn) {
      dismissBtn.addEventListener("click", async () => {
        await fetch("/api/dreams/mark-seen", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ dream_id: dream.id }),
        }).catch(() => {});
        renderProphecyBanner(null);
        loadDreams();
      });
    }
  }

  function renderDreams(dreams) {
    if (!el.dreamsList) return;
    if (!dreams || !dreams.length) {
      el.dreamsList.innerHTML = `<div class="lore-card">The Tribe has not dreamed yet. Click <strong>🌙 Enter Dream Cycle</strong> to weave Era I and paint a prophecy!</div>`;
      return;
    }

    el.dreamsList.innerHTML = dreams
      .map((d) => {
        const imgHtml = d.painting_url
          ? `<img class="dream-card-img" src="${escapeHtml(d.painting_url)}" alt="${escapeHtml(d.era_title)}" data-url="${escapeHtml(d.painting_url)}" data-title="${escapeHtml('Era ' + d.roman + ': ' + d.era_title)}" data-time="${escapeHtml(d.created_at)}" loading="lazy" />`
          : "";
        const symbols = (d.key_symbols || [])
          .map((s) => `<span class="symbol-pill">${escapeHtml(s)}</span>`)
          .join("");
        const v = d.voices || {};
        return `
          <div class="dream-card ${d.seen ? "" : "unseen"}">
            ${imgHtml}
            <div class="dream-card-body">
              <div class="dream-era-label">
                <span>Era ${escapeHtml(d.roman)} &bull; ${escapeHtml(d.timeframe || "")}</span>
                <span>${d.seen ? "" : "✨ NEW"}</span>
              </div>
              <div class="dream-title">${escapeHtml(d.era_title)}</div>
              <div class="dream-summary">${escapeHtml(d.epoch_summary)}</div>
              <div class="dream-symbols">${symbols}</div>
              <div class="dream-prophecy">"${escapeHtml(d.prophecy)}"</div>
              <details class="dream-voices">
                <summary>Whispered Dream Debate (3 voices)</summary>
                <div class="dream-voice-item"><strong>🦴 Primal Chief:</strong> ${escapeHtml(v.primal_chief || "")}</div>
                <div class="dream-voice-item"><strong>⚡ Neon Tinkerer:</strong> ${escapeHtml(v.neon_tinkerer || "")}</div>
                <div class="dream-voice-item"><strong>🌌 Cosmic Oracle:</strong> ${escapeHtml(v.cosmic_oracle || "")}</div>
              </details>
            </div>
          </div>
        `;
      })
      .join("");

    el.dreamsList.querySelectorAll(".dream-card-img").forEach((img) => {
      img.addEventListener("click", () => {
        openLightbox(img.dataset.url, img.dataset.title, img.dataset.time);
      });
    });
  }

  async function loadDreams() {
    try {
      const res = await fetch("/api/dreams");
      const data = await res.json();
      renderDreams(data.dreams || []);
      renderProphecyBanner(data.latest_unseen || null);
    } catch (err) {
      console.error("Failed to load dreams:", err);
    }
  }

  async function triggerDreamCycle() {
    if (el.dreamCycleBtn) el.dreamCycleBtn.disabled = true;
    if (el.runDreamBtn) el.runDreamBtn.disabled = true;
    switchWallTab("dreams");
    showToast(el.dreamFeedback, "🌙 The Tribe gathers around the quiet fire to dream & paint a prophecy...", 25000);
    showChamberToast("🌙 Dream Cycle active — 3 voices debating old carvings & painting a prophecy...", 25000);
    try {
      const res = await fetch("/api/dreams/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paint: true }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
      const d = data.dream;
      showToast(el.dreamFeedback, `✨ Forged Era ${d.roman}: ${d.era_title}!`, 7000);
      showChamberToast(`🌙 Era ${d.roman} prophecy forged: "${d.prophecy}"`, 9000);
      await Promise.all([refreshStatus(), loadLore(el.loreSearchInput.value.trim()), loadPaintings(), loadDreams()]);
    } catch (err) {
      showToast(el.dreamFeedback, `Dream Cycle interrupted: ${err.message}`);
      showChamberToast(`Dream Cycle interrupted: ${err.message}`, 6000);
    } finally {
      if (el.dreamCycleBtn) el.dreamCycleBtn.disabled = false;
      if (el.runDreamBtn) el.runDreamBtn.disabled = false;
    }
  }

  document.querySelectorAll(".wall-tab").forEach((tabBtn) => {
    tabBtn.addEventListener("click", () => switchWallTab(tabBtn.dataset.tab));
  });

  if (el.dreamCycleBtn) {
    el.dreamCycleBtn.addEventListener("click", triggerDreamCycle);
  }
  if (el.runDreamBtn) {
    el.runDreamBtn.addEventListener("click", triggerDreamCycle);
  }

  if (el.attachBtn && el.relicFileInput) {
    el.attachBtn.addEventListener("click", () => el.relicFileInput.click());
    el.relicFileInput.addEventListener("change", () => {
      const file = el.relicFileInput.files?.[0];
      if (file) uploadRelicFile(file, true);
      el.relicFileInput.value = "";
    });
  }

  if (el.vaultUploadBtn && el.relicFileInput) {
    el.vaultUploadBtn.addEventListener("click", () => el.relicFileInput.click());
  }

  if (el.chamber) {
    el.chamber.addEventListener("dragover", (e) => {
      e.preventDefault();
      el.chamber.classList.add("drag-over");
    });
    el.chamber.addEventListener("dragleave", () => {
      el.chamber.classList.remove("drag-over");
    });
    el.chamber.addEventListener("drop", (e) => {
      e.preventDefault();
      el.chamber.classList.remove("drag-over");
      const file = e.dataTransfer?.files?.[0];
      if (file) uploadRelicFile(file, true);
    });
  }

  el.composerInput.addEventListener("paste", (e) => {
    const items = e.clipboardData?.items || [];
    for (const item of items) {
      if (item.kind === "file") {
        const file = item.getAsFile();
        if (file) {
          e.preventDefault();
          uploadRelicFile(file, true);
          break;
        }
      }
    }
  });

  if (el.indexPaintingsBtn) {
    el.indexPaintingsBtn.addEventListener("click", async () => {
      el.indexPaintingsBtn.disabled = true;
      showToast(el.paintFeedback, "Oracle Vision is inspecting all cave paintings...", 15000);
      try {
        const res = await fetch("/api/paintings/index", { method: "POST" });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
        renderGallery(data.paintings || []);
        refreshStatus();
        loadLore(el.loreSearchInput.value.trim());
        showToast(
          el.paintFeedback,
          `Indexed ${data.indexed_count} painting(s) (${data.skipped_count} already indexed).`,
          6000
        );
      } catch (err) {
        showToast(el.paintFeedback, `Vision indexing failed: ${err.message}`);
      } finally {
        el.indexPaintingsBtn.disabled = false;
      }
    });
  }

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

  if (el.lightboxAskBtn) {
    el.lightboxAskBtn.addEventListener("click", () => {
      if (lightboxRelic) {
        setAttachedRelic(lightboxRelic);
        closeLightbox();
        el.composerInput.focus();
        showChamberToast(
          `📎 Attached '${lightboxRelic.title}' — ask the Oracle or Council anything about it!`,
          4500
        );
      }
    });
  }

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
  loadRelics();
  loadDreams();
})();
