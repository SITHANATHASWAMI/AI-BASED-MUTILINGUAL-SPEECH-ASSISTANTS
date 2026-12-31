/* Main VoxTel Global Controller: Auth Gate (incl. Google OAuth + User Name), 7,923-Language Picker, Voice Assistant, SOS Hub, 3 Clean Modules */
(() => {
  const { escapeHtml } = window.VoxTelViews;
  const SESSION_KEY = "voxtel_session_id";
  const savedSession = (() => {
    try { return localStorage.getItem(SESSION_KEY) || ""; } catch (_) { return ""; }
  })();
  const initialSessionId = savedSession || `sess-${Math.random().toString(36).slice(2, 11)}`;
  try { localStorage.setItem(SESSION_KEY, initialSessionId); } catch (_) {}

  const state = {
    user: null,
    customers: [],
    customerId: 1,
    sessionId: initialSessionId,
    languages: {},
    selectedLang: "auto",
    selectedLangName: "Auto-detect · 8 core + ISO",
    autoplay: true,
    health: null,
    activeCategory: "",
    initialized: false,
    handoverActive: false,
    seenAgentTraces: new Set(),
    pollTimer: null,
  };

  function persistSessionId(id) {
    state.sessionId = id;
    try { localStorage.setItem(SESSION_KEY, id); } catch (_) {}
  }

  function toast(msg) {
    const region = document.getElementById("toast-region");
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    region.appendChild(el);
    setTimeout(() => el.remove(), 3600);
  }

  function showAuthError(msg) {
    const box = document.getElementById("auth-error-box");
    if (!msg) { box.hidden = true; return; }
    box.textContent = msg;
    box.hidden = false;
  }

  async function setSelectedLanguage(code, label, applyWholeSite = true) {
    state.selectedLang = code || "auto";
    state.selectedLangName = label || "Auto-detect · 7,923 langs";
    const hiddenSel = document.getElementById("language-select");
    if (hiddenSel) hiddenSel.value = state.selectedLang;
    const lblEl = document.getElementById("selected-lang-label");
    if (lblEl) lblEl.textContent = state.selectedLangName;
    renderQuickPrompts(state.selectedLang);

    // Sync Signup & SOS language dropdowns when available
    const signupLang = document.getElementById("signup-lang");
    if (signupLang && [...signupLang.options].some((o) => o.value === state.selectedLang)) {
      signupLang.value = state.selectedLang;
    }
    const sosLang = document.getElementById("sos-lang");
    if (sosLang && [...sosLang.options].some((o) => o.value === state.selectedLang)) {
      sosLang.value = state.selectedLang;
    }
    const docLang = document.getElementById("doc-target-lang");
    if (docLang && state.selectedLang !== "auto" && [...docLang.options].some((o) => o.value === state.selectedLang)) {
      docLang.value = state.selectedLang;
    }
    const topLang = document.getElementById("global-lang-select");
    if (topLang && state.selectedLang !== "auto" && [...topLang.options].some((o) => o.value === state.selectedLang)) {
      topLang.value = state.selectedLang;
    }

    // Translate the entire Login page AND authenticated website!
    if (applyWholeSite && state.selectedLang !== "auto" && window.VoxTelSiteI18n) {
      await window.VoxTelSiteI18n.applyLanguage(state.selectedLang, state.selectedLangName);
      if (state.initialized) {
        const list = document.getElementById("messages-list");
        if (list && list.querySelector(".welcome-box")) renderWelcome();
      }
    }
  }

  async function detectAndApplyPreloginLanguage(rawText) {
    const text = (rawText || "").trim();
    if (!text) return;
    const pill = document.getElementById("detected-lang-pill");
    pill.hidden = false;
    pill.textContent = "Detecting…";
    try {
      const det = await window.VoxTelAPI.request("/api/languages/detect", {
        method: "POST",
        // Always auto-detect cleanly without biasing toward previous en-US hint
        body: JSON.stringify({ text, language_hint: "auto" }),
      });
      const label = `${det.language_name} (${det.language_code})`;
      pill.textContent = `✓ Detected: ${label} · ${Math.round((det.confidence || 0.95) * 100)}%`;
      await setSelectedLanguage(det.language_code, label, true);
      document.querySelectorAll(".ql-chip").forEach((c) => {
        c.classList.toggle("active", c.dataset.code === det.language_code);
      });
      toast(`Language detected: ${label} — entire site updated!`);
    } catch (err) {
      pill.textContent = `Could not detect: ${err.message}`;
    }
  }

  function enterApp(user, initialTab = "assistant") {
    state.user = user;
    document.getElementById("auth-screen").hidden = true;
    document.getElementById("app-shell").hidden = false;
    window.scrollTo({ top: 0, behavior: "instant" });

    const displayName = (user?.full_name || "Guest").trim();
    document.getElementById("user-name-label").textContent = displayName.split(" ")[0];
    const av = document.getElementById("user-avatar");
    if (user?.avatar_url) {
      av.innerHTML = `<img src="${escapeHtml(user.avatar_url)}" alt="${escapeHtml(displayName)}" />`;
    } else {
      av.textContent = displayName.slice(0, 1).toUpperCase();
    }

    if (!state.initialized) {
      state.initialized = true;
      bootstrapAppData(initialTab);
    } else {
      loadCustomerOverview();
      renderWelcome();
      switchTab(initialTab);
    }
  }

  function showAuthScreen() {
    document.getElementById("app-shell").hidden = true;
    document.getElementById("auth-screen").hidden = false;
  }

  function switchTab(tabName) {
    document.querySelectorAll(".nav-tab").forEach((b) => {
      const active = b.dataset.tab === tabName;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".view-panel").forEach((p) => {
      p.hidden = p.id !== `view-${tabName}`;
    });
    if (tabName === "account") {
      loadCustomerOverview();
      loadPackages(state.activeCategory);
    } else if (tabName === "handover") {
      loadHandovers();
    } else if (tabName === "emergency") {
      window.VoxTelExtras.loadEmergencyHub(toast);
      window.VoxTelRouteMap?.onTabOpened();
    } else if (tabName === "languages") {
      window.VoxTelExtras.loadWorldLanguages("", 0);
    } else if (tabName === "documents") {
      // Initialize inline document translator on first open
      if (window.VoxTelDocTab) window.VoxTelDocTab.init();
    }
  }

  function renderWelcome() {
    const first = (state.user?.full_name || "Friend").split(" ")[0];
    const t = (k, fb) => window.VoxTelSiteI18n?.getString(k, fb) || fb;
    document.getElementById("messages-list").innerHTML = `
      <div class="welcome-box">
        <div class="ai-orb-hero" aria-hidden="true"></div>
        <h3>${escapeHtml(t("welcome_title_pre", "Hi"))} ${escapeHtml(first)}${escapeHtml(t("welcome_title_post", ", how can VoxTel AI help today?"))}</h3>
        <p>${escapeHtml(t("welcome_desc", "Speak naturally or type in any of our 8 core tested voice languages (or extended ISO 639-3 text translation). Check live bills, 5G plans, complaints, human-agent handover, or emergency routes."))}</p>
        <div class="welcome-caps">
          <span class="welcome-cap">🎤 Live Voice STT</span>
          <span class="welcome-cap">🌐 8 Core Voices + ISO</span>
          <span class="welcome-cap">🗄️ Live MySQL + RAG</span>
          <span class="welcome-cap">🔊 Neural TTS</span>
          <span class="welcome-cap">👤 Agent Handover</span>
        </div>
      </div>`;
  }

  function showTypingIndicator() {
    const list = document.getElementById("messages-list");
    const el = document.createElement("div");
    el.id = "ai-typing-indicator";
    el.className = "msg msg-assistant";
    el.innerHTML = `<div class="typing-bubble" aria-label="VoxTel AI is thinking"><span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span></div>`;
    list.appendChild(el);
    list.scrollTop = list.scrollHeight;
  }

  function hideTypingIndicator() {
    document.getElementById("ai-typing-indicator")?.remove();
  }

  function renderQuickPrompts(langKey) {
    const container = document.getElementById("quick-prompts");
    const items = [...(window.VOXTEL_PROMPTS[langKey] || window.VOXTEL_PROMPTS.auto)];
    if (langKey === "auto") {
      items.push({ label: "🚨 Emergency SOS", text: "Emergency help me, I need an ambulance!" });
    }
    container.innerHTML = "";
    items.forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "prompt-chip";
      btn.textContent = p.label;
      btn.title = p.text;
      btn.addEventListener("click", () => sendMessage(p.text, "quick_prompt", 0.98));
      container.appendChild(btn);
    });
  }

  function showSttPreview({ text, lang, confidence, source }) {
    const bar = document.getElementById("stt-preview-bar");
    if (!bar) return;
    bar.hidden = false;
    document.getElementById("stt-prev-text").textContent = text || "";
    document.getElementById("stt-prev-lang").textContent = `Lang: ${lang || "Auto"}`;
    const pct = Math.round(Number(confidence ?? 0.92) * 100);
    document.getElementById("stt-prev-conf").textContent = `STT Conf: ${pct}% (${source || "voice"})`;
  }

  function appendUserMessage(text, source, sttConf = null) {
    const list = document.getElementById("messages-list");
    const welcome = list.querySelector(".welcome-box");
    if (welcome) welcome.remove();
    const wrap = document.createElement("div");
    wrap.className = "msg msg-user";
    const srcLabel =
      source === "web_speech_api"
        ? "Voice STT"
        : source === "gemini_transcribe_1"
          ? "Gemini STT"
          : source === "openai_whisper"
            ? "Whisper STT"
            : source === "history"
              ? "Saved Turn"
              : "Text";
    const confTag = sttConf !== null && sttConf !== undefined ? ` <span class="meta-tag meta-tag-emerald">Conf ${Math.round(Number(sttConf) * 100)}%</span>` : "";
    wrap.innerHTML = `
      <div class="msg-bubble">${escapeHtml(text)}</div>
      <div class="msg-meta"><span class="meta-tag">${srcLabel}</span>${confTag}</div>`;
    list.appendChild(wrap);
    list.scrollTop = list.scrollHeight;
  }

  function appendAssistantMessage(trace) {
    const list = document.getElementById("messages-list");
    const isHo = trace.handover?.triggered;
    const isEmg = trace.emergency?.detected;
    const wrap = document.createElement("div");
    wrap.className = `msg msg-assistant ${isEmg ? "msg-emergency" : isHo ? "msg-handover" : ""}`;

    const langName = trace.language?.language_name || trace.language?.language_code;
    const audioUrl = trace.tts?.audio_url;
    const respText = trace.response?.text || "";
    const englishDraft = trace.response?.english_draft || "";
    const showDraft = !isEmg && englishDraft && englishDraft !== respText && trace.response?.translated_to_native;
    const ragChips = (trace.rag?.documents || [])
      .filter((d) => Number(d.score || 0) > 0)
      .slice(0, 3)
      .map((d) => `<span class="source-chip">📄 ${escapeHtml(d.title)} <span class="mono">(${Number(d.score).toFixed(2)})</span></span>`)
      .join("");
    const entEntries = Object.entries(trace.entities || {});
    const entChips = entEntries
      .map(([k, v]) => `<span class="entity-chip">${escapeHtml(k)}: <strong class="mono">${escapeHtml(v)}</strong></span>`)
      .join("");

    const intentLabel = trace.intent_label || String(trace.intent || "").toUpperCase();
    const dbCount = (trace.rag?.account_facts || []).length;
    const dbChip = dbCount ? `<span class="db-chip">🗄️ ${dbCount} Live DB record${dbCount > 1 ? "s" : ""} grounded</span>` : "";

    wrap.innerHTML = `
      <div class="msg-bubble">${escapeHtml(respText)}
        ${showDraft ? `<div style="margin-top:8px;padding-top:6px;border-top:1px solid #e4ece9;font-size:12px;color:#52656f;"><strong>EN:</strong> ${escapeHtml(englishDraft)}</div>` : ""}
        ${ragChips || dbChip ? `<div class="rag-source-chips">${ragChips}${dbChip}</div>` : ""}
        ${entChips ? `<div class="entity-chips">${entChips}</div>` : ""}
      </div>
      <div class="msg-meta">
        ${isEmg ? `<span class="meta-tag meta-tag-red">🚨 SOS ${escapeHtml(trace.emergency.alert?.alert_code || "")} · Call ${escapeHtml(trace.emergency.helpline || "112")}</span>` : ""}
        <span class="meta-tag meta-tag-teal">${escapeHtml(langName)} (${Math.round((trace.language?.confidence || 0) * 100)}%)</span>
        <span class="meta-tag">${escapeHtml(intentLabel)} (${Math.round((trace.intent_confidence || 0) * 100)}%)</span>
        <span class="meta-tag meta-tag-emerald">RAG ${Number(trace.rag?.top_score || 0).toFixed(2)}</span>
        ${isHo ? `<span class="meta-tag meta-tag-amber">Handover ${escapeHtml(trace.handover.ticket_code || "")}</span>` : ""}
        <button type="button" class="play-audio-btn">▶ Listen (${escapeHtml(trace.tts?.provider || "browser")})</button>
      </div>`;

    wrap.querySelector(".play-audio-btn").addEventListener("click", () => {
      window.VoxTelVoice.playReply(audioUrl, respText, trace.language?.language_code);
    });

    // Smart interactive follow-up action chips
    const fuWrap = document.createElement("div");
    fuWrap.className = "ai-followups";
    const followups = [];
    if (isEmg) {
      followups.push({ label: "🗺️ Open Live Safe Route Map", action: () => switchTab("emergency"), sos: true });
    } else if (isHo) {
      followups.push({ label: "👤 Open Agent Console", action: () => switchTab("handover") });
    } else if (trace.intent === "live_translate") {
      followups.push({ label: "hello → हिन्दी", query: "translate hello to hindi" });
      followups.push({ label: "how are you → తెలుగు", query: "translate how are you to telugu" });
      followups.push({ label: "thank you → Español", query: "translate thank you to spanish" });
    } else if (trace.intent === "bill_inquiry") {
      followups.push({ label: "📄 View Bills & Line Items", action: () => switchTab("account") });
      followups.push({ label: "I was overcharged — dispute bill", query: "I was overcharged on my bill, connect me to a human agent" });
    } else if (trace.intent === "package_inquiry") {
      followups.push({ label: "📦 Browse All Plans", action: () => switchTab("account") });
      followups.push({ label: "Tell me about international roaming", query: "Tell me about international roaming packs" });
    } else {
      followups.push({ label: "Check my bill", query: "What is my outstanding bill?" });
      followups.push({ label: "Available 5G plans", query: "What service packages are available?" });
    }
    followups.forEach((f) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `followup-btn ${f.sos ? "followup-btn-sos" : ""}`;
      btn.textContent = f.label;
      btn.addEventListener("click", () => (f.action ? f.action() : sendMessage(f.query, "quick_prompt", 0.98)));
      fuWrap.appendChild(btn);
    });
    wrap.appendChild(fuWrap);

    list.appendChild(wrap);
    list.scrollTop = list.scrollHeight;
    if (state.autoplay) window.VoxTelVoice.playReply(audioUrl, respText, trace.language?.language_code);
  }

  function appendHumanAgentMessage(agentName, text, traceId = "") {
    if (traceId && state.seenAgentTraces.has(traceId)) return;
    if (traceId) state.seenAgentTraces.add(traceId);
    const list = document.getElementById("messages-list");
    list.querySelector(".welcome-box")?.remove();
    const wrap = document.createElement("div");
    wrap.className = "msg msg-assistant msg-agent-human";
    wrap.innerHTML = `
      <div class="msg-bubble"><strong style="color:#065f46;font-size:12px;display:block;margin-bottom:3px;">👤 Live Human Agent · ${escapeHtml(agentName || "Support")}</strong>${escapeHtml(text)}</div>
      <div class="msg-meta"><span class="meta-tag meta-tag-emerald">Human Reply</span></div>`;
    list.appendChild(wrap);
    list.scrollTop = list.scrollHeight;
  }

  function updatePipelineStrip(trace) {
    const strip = document.getElementById("task15-pipeline");
    if (!strip || !trace) return;
    const setNode = (stage, text, cls = "done") => {
      const node = strip.querySelector(`[data-stage="${stage}"]`);
      if (!node) return;
      node.className = `pipe-node ${cls}`;
      const sm = node.querySelector("small");
      if (sm) sm.textContent = text;
    };
    const intentLabel = trace.intent_label || String(trace.intent || "").toUpperCase();
    const sttPct = trace.input?.stt_confidence !== undefined ? `${Math.round(Number(trace.input.stt_confidence) * 100)}%` : "—";
    setNode("stt", `${trace.input?.source || "text"} · ${sttPct}`, "done");
    setNode("lang", `${trace.language?.language_code || "?"} · ${intentLabel} (${Math.round((trace.intent_confidence || 0) * 100)}%)`, "done");
    setNode("rag", `Top ${Number(trace.rag?.top_score || 0).toFixed(2)} · ${(trace.rag?.documents || []).length} docs`, "done");
    setNode("llm", (trace.response?.provider || "LLM").replace(/^gemini:/, "Gemini "), "done");
    setNode("tts", trace.tts?.provider || "browser", trace.tts?.success ? "done" : "active");
    if (trace.handover?.triggered) {
      setNode("handover", `Ticket ${trace.handover.ticket_code || "Open"}`, "escalated");
    } else {
      setNode("handover", `Score ${Number(trace.handover?.escalation_score || 0).toFixed(2)} (AI OK)`, "done");
    }
  }

  function renderTrace(trace) {
    updatePipelineStrip(trace);
    document.getElementById("trace-latency").textContent = `${trace.total_latency_ms} ms`;
    const body = document.getElementById("pipeline-trace-body");
    const t = trace.module_timings_ms || {};
    const ragDocs = (trace.rag?.documents || [])
      .map((d) => `<div class="rag-item"><strong>${escapeHtml(d.title)}</strong> <span class="mono">(${Number(d.score).toFixed(2)})</span></div>`)
      .join("");
    const topIntents = (trace.top_3_intents || [])
      .map((x) => `<span class="meta-tag">${escapeHtml(x.intent)}: ${Math.round(Number(x.score || 0) * 100)}%</span>`)
      .join(" ");
    const entitiesHtml = Object.entries(trace.entities || {})
      .map(([k, v]) => `<span class="entity-chip">${escapeHtml(k)}: <strong class="mono">${escapeHtml(v)}</strong></span>`)
      .join("");
    const factsHtml = (trace.rag?.account_facts || [])
      .map((f) => `<div class="rag-item" style="font-size:11px;color:#334155;">• ${escapeHtml(f)}</div>`)
      .join("");
    const hoScore = Number(trace.handover?.escalation_score || 0).toFixed(2);
    const intentLabel = trace.intent_label || String(trace.intent || "").toUpperCase();
    const sttPct = trace.input?.stt_confidence !== undefined ? `${Math.round(Number(trace.input.stt_confidence) * 100)}%` : "—";
    body.className = "";
    body.innerHTML = `
      <div class="trace-step"><div><strong>1. STT Recognition</strong><small>${escapeHtml(trace.input?.source)} · conf ${sttPct}</small></div><span class="mono">${t.m02_speech_recognition ?? 0} ms</span></div>
      <div class="trace-step"><div><strong>2. Lang &amp; Intent</strong><small>${escapeHtml(trace.language?.language_name || trace.language?.language_code)} (${Math.round((trace.language?.confidence || 0) * 100)}%) → <strong>${escapeHtml(intentLabel)}</strong> (${Math.round((trace.intent_confidence || 0) * 100)}%)</small></div><span class="mono">${t.m03_language_intent ?? 0} ms</span></div>
      ${topIntents ? `<div style="display:flex;flex-wrap:wrap;gap:4px;margin:2px 0 6px;">${topIntents}</div>` : ""}
      ${entitiesHtml ? `<div class="entity-chips" style="margin:0 0 6px;">${entitiesHtml}</div>` : ""}
      <div class="trace-step"><div><strong>3. RAG + MySQL Facts</strong><small>Top score ${Number(trace.rag?.top_score || 0).toFixed(2)} · ${(trace.rag?.documents || []).length} chunks</small></div><span class="mono">${t.m04_rag_knowledge ?? 0} ms</span></div>
      <div class="trace-step"><div><strong>4. Handover Gate</strong><small>${trace.emergency?.detected ? `SOS ${trace.emergency.alert?.alert_code}` : trace.handover?.triggered ? `Escalated ${trace.handover.ticket_code} (score ${hoScore})` : `AI Resolved (score ${hoScore})`}</small></div><span class="mono">${t.m07_handover ?? 0} ms</span></div>
      <div class="trace-step"><div><strong>5. LLM Response</strong><small>${escapeHtml(trace.response?.provider)}</small></div><span class="mono">${t.m05_response_generator ?? 0} ms</span></div>
      <div class="trace-step"><div><strong>6. Speech Synthesis</strong><small>${escapeHtml(trace.tts?.provider)} · ${escapeHtml(trace.tts?.voice || "browser")}</small></div><span class="mono">${t.m06_speech_synthesis ?? 0} ms</span></div>
      <div class="rag-list"><div class="kpi-label">Retrieved Knowledge Sources</div>${ragDocs || "<div class='record-sub'>None</div>"}</div>
      ${factsHtml ? `<div class="rag-list" style="margin-top:8px;"><div class="kpi-label">Account Facts Grounded</div>${factsHtml}</div>` : ""}
      <div class="record-sub mono" style="margin-top:8px;">Trace: ${escapeHtml(trace.trace_id)}</div>`;
  }

  async function sendMessage(text, source = "text_input", sttConf = 0.96) {
    const cleaned = text.trim();
    if (!cleaned) return;
    const sendBtn = document.getElementById("send-btn");
    document.getElementById("chat-input").value = "";
    sendBtn.disabled = true;
    appendUserMessage(cleaned, source, source === "text_input" || source === "quick_prompt" ? null : sttConf);
    showTypingIndicator();
    try {
      const trace = await window.VoxTelAPI.sendChat({
        text: cleaned,
        customer_id: state.customerId,
        session_id: state.sessionId,
        language_hint: state.selectedLang,
        source,
        stt_confidence: sttConf,
        user_name: state.user?.full_name || null,
      });
      if (source !== "text_input" && source !== "quick_prompt") {
        showSttPreview({
          text: cleaned,
          lang: `${trace.language?.language_name || trace.language?.language_code} (${Math.round((trace.language?.confidence || 0) * 100)}%)`,
          confidence: sttConf,
          source,
        });
      }
      hideTypingIndicator();
      appendAssistantMessage(trace);
      renderTrace(trace);
      loadCustomerOverview();
      if (trace.emergency?.detected) {
        toast(`🚨 Emergency SOS ${trace.emergency.alert?.alert_code} triggered!`);
      } else if (trace.handover?.triggered) {
        state.handoverActive = true;
        startAgentReplyPoll();
        toast(`Escalated to human agent: ${trace.handover.ticket_code}`);
        loadHandovers();
      }
    } catch (err) {
      hideTypingIndicator();
      toast(`Error: ${err.message}`);
    } finally {
      sendBtn.disabled = false;
    }
  }

  let pickerCallback = null;

  async function openLanguagePicker(onPick = null) {
    pickerCallback = typeof onPick === "function" ? onPick : null;
    const modal = document.getElementById("lang-picker-modal");
    const feat = document.getElementById("picker-featured");
    feat.innerHTML = `
      <button type="button" class="pill-btn ${state.selectedLang === "auto" ? "active" : ""}" data-code="auto" data-label="Auto-detect · 7,923 langs">Auto-detect</button>
      <button type="button" class="pill-btn" data-code="en-IN" data-label="English (India)">English</button>
      <button type="button" class="pill-btn" data-code="hi-IN" data-label="हिन्दी · Hindi">हिन्दी</button>
      <button type="button" class="pill-btn" data-code="ta-IN" data-label="தமிழ் · Tamil">தமிழ்</button>
      <button type="button" class="pill-btn" data-code="te-IN" data-label="తెలుగు · Telugu">తెలుగు</button>
      <button type="button" class="pill-btn" data-code="kn-IN" data-label="ಕನ್ನಡ · Kannada">ಕನ್ನಡ</button>
      <button type="button" class="pill-btn" data-code="bn-IN" data-label="বাংলা · Bengali">বাংলা</button>
      <button type="button" class="pill-btn" data-code="es-ES" data-label="Español">Español</button>
      <button type="button" class="pill-btn" data-code="fr-FR" data-label="Français">Français</button>
    `;
    feat.querySelectorAll("button").forEach((b) =>
      b.addEventListener("click", () => {
        if (pickerCallback) {
          pickerCallback(b.dataset.code, b.dataset.label);
        } else {
          setSelectedLanguage(b.dataset.code, b.dataset.label);
          toast(`Language set: ${b.dataset.label}`);
        }
        modal.close();
      })
    );
    document.getElementById("picker-search-input").value = "";
    await searchPickerLanguages("");
    modal.showModal();
  }

  async function searchPickerLanguages(q) {
    const data = await window.VoxTelAPI.searchLanguages(q, 0, 90);
    const list = document.getElementById("picker-results-list");
    list.innerHTML = (data.items || [])
      .map(
        (l) => `
        <button type="button" class="picker-item" data-code="${escapeHtml(l.code)}" data-label="${escapeHtml(l.name)} (${escapeHtml(l.alpha_3 || l.code)})">
          <strong>${escapeHtml(l.name)}</strong>
          <span>${escapeHtml(l.alpha_3 || l.code)} · Tier ${l.tier} · ${escapeHtml(l.tier_label)}</span>
        </button>`
      )
      .join("");
    list.querySelectorAll(".picker-item").forEach((btn) =>
      btn.addEventListener("click", () => {
        if (pickerCallback) {
          pickerCallback(btn.dataset.code, btn.dataset.label);
        } else {
          setSelectedLanguage(btn.dataset.code, btn.dataset.label);
          toast(`Language set: ${btn.dataset.label}`);
        }
        document.getElementById("lang-picker-modal").close();
      })
    );
  }

  async function loadHealth() {
    const pill = document.getElementById("db-status-pill");
    const txt = document.getElementById("db-status-text");
    try {
      const h = await window.VoxTelAPI.getHealth();
      state.health = h;
      state.languages = h.languages || {};
      if (h.world_languages_count) {
        const el = document.getElementById("hero-lang-count");
        if (el) el.textContent = Number(h.world_languages_count).toLocaleString();
      }
      if (h.database?.connected) {
        pill.className = "status-pill status-connected";
        txt.textContent = "MySQL Live";
      } else {
        pill.className = "status-pill status-demo";
        txt.textContent = "MySQL Demo";
      }
    } catch (_) {
      pill.className = "status-pill status-demo";
      txt.textContent = "Offline";
    }
  }

  async function loadCustomers() {
    const data = await window.VoxTelAPI.getCustomers();
    state.customers = data.customers || [];
    const sel = document.getElementById("customer-select");
    sel.innerHTML = state.customers.map((c) => `<option value="${c.customer_id}">Linked bill acct: ${escapeHtml(c.account_number)} (${escapeHtml(c.city)})</option>`).join("");
    if (state.customers.length) {
      state.customerId = state.customers[0].customer_id;
      sel.value = String(state.customerId);
    }
  }

  async function loadCustomerOverview() {
    const ctx = await window.VoxTelAPI.getCustomerOverview(state.customerId);
    const c = ctx.customer || {};
    const sub = ctx.subscription;
    const bills = ctx.bills || [];
    const complaints = ctx.complaints || [];

    // ALWAYS prioritize the signed-in user's name from Login/Signup/Google!
    const activeName = state.user?.full_name || c.full_name || "User";
    document.getElementById("cust-name").textContent = activeName;
    document.getElementById("cust-segment").textContent = c.segment || "Customer";
    document.getElementById("cust-meta").textContent = `${state.user?.email || c.email || ""} · ${c.account_number || ""}`;

    const unpaid = bills.filter((b) => b.status === "unpaid" || b.status === "overdue");
    if (unpaid.length) {
      const b = unpaid[0];
      document.getElementById("kpi-bill").textContent = `${b.currency} ${(Number(b.amount_due) - Number(b.amount_paid)).toFixed(0)}`;
      document.getElementById("kpi-bill-due").textContent = `Due ${b.due_date}`;
    } else {
      document.getElementById("kpi-bill").textContent = "Paid";
      document.getElementById("kpi-bill-due").textContent = "No dues";
    }
    document.getElementById("kpi-complaints").textContent = String(complaints.filter((x) => x.status !== "resolved").length);
    document.getElementById("kpi-plan-name").textContent = sub?.package?.name || "—";

    const used = Number(sub?.data_used_gb || 0);
    const total = Number(sub?.package?.data_gb || 100);
    const pct = Math.min(100, Math.round((used / Math.max(1, total)) * 100));
    document.getElementById("kpi-data-text").textContent = `${used.toFixed(1)} / ${total.toFixed(0)} GB`;
    document.getElementById("kpi-data-bar").style.width = `${pct}%`;
    document.getElementById("kpi-data-bar-wrap").setAttribute("aria-valuenow", String(pct));
    document.getElementById("bills-storage-chip").textContent = ctx.storage_mode === "mysql_live" ? "MySQL 8.0 Live" : "Demo Cache (MySQL pending)";

    document.getElementById("bills-container").innerHTML = bills.map((b) => `
      <div class="record-card">
        <div class="record-top"><span class="record-title mono">${escapeHtml(b.bill_number)} · ${escapeHtml(b.billing_period)}</span><span class="badge badge-${escapeHtml(b.status)}">${escapeHtml(b.status)}</span></div>
        <div class="record-sub">Amount: <strong>${escapeHtml(b.currency)} ${Number(b.amount_due).toFixed(2)}</strong> · Due ${escapeHtml(b.due_date)}</div>
        <div class="line-items">${(b.line_items_json || []).map((li) => `<div class="line-item"><span>${escapeHtml(li.label)}</span><span class="mono">${Number(li.amount).toFixed(2)}</span></div>`).join("")}</div>
      </div>`).join("") || `<div class="record-sub">No bills available.</div>`;

    document.getElementById("complaints-container").innerHTML = complaints.map((x) => `
      <div class="record-card">
        <div class="record-top"><span class="record-title mono">${escapeHtml(x.ticket_number)} · ${escapeHtml(x.category)}</span><span class="badge badge-${escapeHtml(x.status)}">${escapeHtml(x.status.replace("_"," "))}</span></div>
        <div style="font-weight:600;font-size:13px;">${escapeHtml(x.subject)}</div>
        <div class="record-sub">${escapeHtml(x.resolution_note || x.description)}</div>
      </div>`).join("") || `<div class="record-sub">No complaints found.</div>`;
  }

  async function loadPackages(category = "") {
    const data = await window.VoxTelAPI.getPackages(category);
    document.getElementById("packages-grid").innerHTML = (data.packages || []).map((p) => `
      <div class="pkg-card">
        <div class="record-top"><span class="badge badge-open">${escapeHtml(p.category)}</span><span class="mono record-sub">${escapeHtml(p.package_code)}</span></div>
        <strong>${escapeHtml(p.name)}</strong>
        <div class="pkg-price mono">${escapeHtml(p.currency)} ${Number(p.monthly_price).toFixed(0)}<span style="font-size:12px;font-weight:500;color:#5d698c;"> / ${p.validity_days}d</span></div>
        <div class="record-sub">${escapeHtml(p.description)}</div>
        <ul class="pkg-features">${(p.features_json || []).map((f) => `<li>${escapeHtml(f)}</li>`).join("")}</ul>
      </div>`).join("");
  }

  function startAgentReplyPoll() {
    if (state.pollTimer) return;
    state.pollTimer = setInterval(async () => {
      if (!state.user || !state.handoverActive) return;
      try {
        const res = await window.VoxTelAPI.getSessionTurns(state.sessionId);
        (res.turns || []).forEach((turn) => {
          if (turn.role === "agent") {
            const raw = turn.raw_text || turn.response_text || "";
            const ag = (turn.provider || "human_agent:Support").replace(/^human_agent:/, "");
            appendHumanAgentMessage(ag, raw, turn.trace_id);
          }
        });
      } catch (_) {}
    }, 6000);
  }

  async function loadSessionHistory() {
    try {
      const res = await window.VoxTelAPI.getSessionTurns(state.sessionId);
      const turns = res.turns || [];
      if (!turns.length) { renderWelcome(); return; }
      const list = document.getElementById("messages-list");
      list.innerHTML = "";
      turns.forEach((turn) => {
        if (turn.role === "agent") {
          const ag = (turn.provider || "human_agent:Support").replace(/^human_agent:/, "");
          appendHumanAgentMessage(ag, turn.raw_text || turn.response_text || "", turn.trace_id);
          state.handoverActive = true;
        } else {
          appendUserMessage(turn.raw_text || "", "history");
          if (turn.response_text) {
            appendAssistantMessage({
              language: { language_code: turn.detected_language, language_name: turn.detected_language, confidence: turn.language_confidence || 0.9 },
              intent: turn.intent || "general",
              intent_confidence: turn.intent_confidence || 0.9,
              rag: { top_score: turn.rag_score || 0, documents: turn.rag_sources_json || [] },
              entities: {},
              response: { text: turn.response_text, provider: turn.provider || "history" },
              tts: { provider: "browser", audio_url: turn.audio_file_path || null },
              handover: { triggered: Boolean(turn.handover_triggered), ticket_code: "" },
              emergency: { detected: false },
            });
            if (turn.handover_triggered) state.handoverActive = true;
          }
        }
      });
      if (state.handoverActive) startAgentReplyPoll();
    } catch (_) {
      renderWelcome();
    }
  }

  async function loadHandovers() {
    const data = await window.VoxTelAPI.getHandovers();
    const avail = data.agent_availability;
    if (avail) {
      const sel = document.getElementById("agent-availability-select");
      const dot = document.getElementById("agent-status-dot");
      if (sel) sel.value = avail.status || "available";
      if (dot) dot.style.background = avail.status === "available" ? "#10b981" : avail.status === "busy" ? "#f59e0b" : "#94a3b8";
    }
    window.VoxTelViews.renderHandovers(data.tickets || [], {
      onUpdate: async (code, payload) => {
        await window.VoxTelAPI.updateHandover(code, payload);
        toast(`Updated handover ticket ${code} (${payload.status.replace("_", " ")})`);
        loadHandovers();
      },
      onReply: async (code, payload) => {
        await window.VoxTelAPI.replyHandover(code, payload);
        toast(`Sent reply to customer on ${code}`);
        loadHandovers();
        // Refresh customer chat thread if open
        if (state.sessionId) loadSessionHistory();
      },
    });
  }

  async function loadModules() {
    const data = await window.VoxTelAPI.getModuleOutputs();
    window.VoxTelViews.renderModules(data.modules || [], async (mod, path) => {
      const res = await window.VoxTelAPI.readModuleFile(mod, path);
      document.getElementById("viewer-title").textContent = `${mod} / ${path}`;
      document.getElementById("viewer-path").textContent = path;
      document.getElementById("viewer-code").textContent = res.binary ? `${res.message}\nSize: ${res.size_bytes} bytes` : res.json ? JSON.stringify(res.json, null, 2) : res.content;
    });
  }

  async function loadCompareMetrics() {
    try {
      const [langStats, modData, metricsFile] = await Promise.all([
        window.VoxTelAPI.getLanguageStats(),
        window.VoxTelAPI.getModuleOutputs(),
        window.VoxTelAPI.readModuleFile("module1_voice_ai", "evaluation_metrics.json").catch(() => null),
      ]);
      if (langStats?.total_languages) {
        document.getElementById("cmp-lang-total").textContent = Number(langStats.total_languages).toLocaleString();
        document.getElementById("cmp-lang-breakdown").textContent =
          `${langStats.tier_1_neural_voice_nlg} Tier-1 · ${langStats.tier_2_translate_relay} Tier-2 · ${Number(langStats.tier_3_iso639_registry).toLocaleString()} Tier-3`;
      }
      if (modData?.modules) {
        const totalFiles = modData.modules.reduce((acc, m) => acc + (m.file_count || 0), 0);
        document.getElementById("cmp-mod-count").textContent = `${modData.modules.length} Modules`;
        document.getElementById("cmp-artifact-total").textContent = `${totalFiles} live artifacts in output/`;
      }
      if (metricsFile?.json?.cv_accuracy_mean) {
        const acc = (Number(metricsFile.json.cv_accuracy_mean) * 100).toFixed(1);
        document.getElementById("cmp-cv-acc").textContent = `${acc}%`;
        document.getElementById("cmp-cv-meta").textContent =
          `${metricsFile.json.intent_count} intents · ${metricsFile.json.samples} multilingual samples`;
      }
    } catch (_) {}
  }

  function showDbModal() {
    const modal = document.getElementById("db-modal");
    const db = state.health?.database || {};
    document.getElementById("db-modal-body").innerHTML = db.connected
      ? `<p><span class="badge badge-paid">Connected</span> MySQL <strong>${escapeHtml(db.version || "")}</strong> at <code>${escapeHtml(db.host)}:${escapeHtml(db.port)}/${escapeHtml(db.database)}</code>.</p>`
      : `<p><span class="badge badge-pending">Setup Required</span> Running in demo mode. To connect MySQL, set MYSQL_HOST (remote), MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE=voxtel_telecom in Vercel Environment Variables then Redeploy.</p>
         <pre>${escapeHtml(db.error || "Unknown error")}</pre>
         <ol><li>Edit <code>.env</code> and set <code>MYSQL_PASSWORD</code>.</li><li>Click <strong>Initialize MySQL Schema &amp; Seed Data</strong> below.</li></ol>`;
    modal.showModal();
  }

  function wireAuthEvents() {
    // --- STEP 1: Pre-Login Voice / Type Language Identification ---
    const preInput = document.getElementById("prelogin-lang-input");
    const preDetectBtn = document.getElementById("prelogin-detect-btn");
    const preMicBtn = document.getElementById("prelogin-mic-btn");

    preDetectBtn.addEventListener("click", () => detectAndApplyPreloginLanguage(preInput.value));
    preInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        detectAndApplyPreloginLanguage(preInput.value);
      }
    });
    document.getElementById("prelogin-browse-langs").addEventListener("click", openLanguagePicker);

    preMicBtn.addEventListener("click", () => {
      if (preMicBtn.classList.contains("recording")) {
        window.VoxTelVoice.stopRecognition();
        return;
      }
      const started = window.VoxTelVoice.startRecognition({
        lang: state.selectedLang !== "auto" ? state.selectedLang : "en-IN",
        onInterim: (txt) => { preInput.value = txt; },
        onFinal: (txt) => {
          preInput.value = txt;
          detectAndApplyPreloginLanguage(txt);
        },
        onError: (msg) => { toast(msg); preMicBtn.classList.remove("recording"); preMicBtn.setAttribute("aria-pressed", "false"); },
        onEnd: () => { preMicBtn.classList.remove("recording"); preMicBtn.setAttribute("aria-pressed", "false"); },
      });
      if (started) { preMicBtn.classList.add("recording"); preMicBtn.setAttribute("aria-pressed", "true"); }
    });

    document.querySelectorAll(".ql-chip").forEach((chip) => {
      chip.addEventListener("click", async () => {
        preInput.value = chip.dataset.sample || chip.dataset.label;
        document.querySelectorAll(".ql-chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        const pill = document.getElementById("detected-lang-pill");
        pill.hidden = false;
        pill.textContent = `✓ Selected: ${chip.dataset.label}`;
        await setSelectedLanguage(chip.dataset.code, chip.dataset.label, true);
        toast(`Website switched to ${chip.dataset.label}!`);
      });
    });

    const swLogin = document.getElementById("switch-login");
    const swSignup = document.getElementById("switch-signup");
    const fLogin = document.getElementById("login-form");
    const fSignup = document.getElementById("signup-form");

    swLogin.addEventListener("click", () => {
      swLogin.classList.add("active"); swSignup.classList.remove("active");
      fLogin.hidden = false; fSignup.hidden = true;
      document.getElementById("auth-heading").textContent = window.VoxTelSiteI18n?.getString("login_heading", "Welcome back!") || "Welcome back!";
      showAuthError("");
    });
    swSignup.addEventListener("click", () => {
      swSignup.classList.add("active"); swLogin.classList.remove("active");
      fSignup.hidden = false; fLogin.hidden = true;
      document.getElementById("auth-heading").textContent = window.VoxTelSiteI18n?.getString("signup_heading", "Create your VoxTel account") || "Create your VoxTel account";
      showAuthError("");
    });

    async function runWithBusy(btn, busyText, fn) {
      if (!btn || btn.disabled) return;
      const origHtml = btn.innerHTML;
      btn.disabled = true;
      btn.textContent = busyText;
      try {
        await fn();
      } catch (err) {
        showAuthError(err?.message || "Connection error — please try again.");
      } finally {
        btn.disabled = false;
        btn.innerHTML = origHtml;
      }
    }

    fLogin.addEventListener("submit", async (e) => {
      e.preventDefault();
      showAuthError("");
      const btn = document.getElementById("login-submit-btn") || fLogin.querySelector("button[type='submit']");
      await runWithBusy(btn, "Signing in…", async () => {
        const res = await window.VoxTelAPI.login({
          email: document.getElementById("login-email").value,
          password: document.getElementById("login-password").value,
          full_name: document.getElementById("login-name").value.trim() || undefined,
        });
        window.VoxTelAPI.setToken(res.token);
        toast(`Welcome, ${res.user.full_name}!`);
        enterApp(res.user);
      });
    });

    fSignup.addEventListener("submit", async (e) => {
      e.preventDefault();
      showAuthError("");
      const btn = document.getElementById("signup-submit-btn") || fSignup.querySelector("button[type='submit']");
      await runWithBusy(btn, "Creating account…", async () => {
        const res = await window.VoxTelAPI.signup({
          full_name: document.getElementById("signup-name").value,
          email: document.getElementById("signup-email").value,
          phone_number: document.getElementById("signup-phone").value,
          preferred_language: document.getElementById("signup-lang").value,
          password: document.getElementById("signup-password").value,
        });
        window.VoxTelAPI.setToken(res.token);
        toast(`Account created! Welcome, ${res.user.full_name}!`);
        enterApp(res.user);
      });
    });

    document.getElementById("google-signin-btn").addEventListener("click", async (e) => {
      showAuthError("");
      const btn = e.currentTarget;
      await runWithBusy(btn, "Redirecting to Google…", async () => {
        const res = await window.VoxTelAPI.getGoogleUrl();
        if (res.configured && res.url) window.location.href = res.url;
        else showAuthError(res.message || "Google OAuth is not configured.");
      });
    });

    document.getElementById("demo-guest-btn").addEventListener("click", async (e) => {
      showAuthError("");
      const btn = e.currentTarget;
      await runWithBusy(btn, "Entering demo…", async () => {
        const enteredName = document.getElementById("guest-name-input").value.trim();
        const res = await window.VoxTelAPI.request("/api/auth/demo", {
          method: "POST",
          body: JSON.stringify({
            full_name: enteredName || undefined,
            preferred_language: state.selectedLang !== "auto" ? state.selectedLang : "en-IN",
          }),
        });
        window.VoxTelAPI.setToken(res.token);
        toast(`Welcome, ${res.user.full_name}!`);
        enterApp(res.user);
      });
    });

    document.getElementById("auth-emergency-jump").addEventListener("click", async (e) => {
      showAuthError("");
      const btn = e.currentTarget;
      await runWithBusy(btn, "Opening SOS Hub…", async () => {
        const enteredName = document.getElementById("guest-name-input").value.trim();
        const res = await window.VoxTelAPI.request("/api/auth/demo", {
          method: "POST",
          body: JSON.stringify({ full_name: enteredName || "Emergency Caller" }),
        });
        window.VoxTelAPI.setToken(res.token);
        enterApp(res.user, "emergency");
      });
    });

    document.getElementById("logout-btn").addEventListener("click", async () => {
      try { await window.VoxTelAPI.logout(); } catch (_) {}
      window.VoxTelAPI.setToken("");
      state.user = null;
      showAuthScreen();
      toast("Signed out safely");
    });
  }

  function wireAppEvents() {
    document.querySelectorAll(".nav-tab").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
    document.getElementById("sos-quick-btn").addEventListener("click", () => switchTab("emergency"));
    document.getElementById("customer-select").addEventListener("change", (e) => {
      state.customerId = Number(e.target.value);
      state.sessionId = `sess-${Math.random().toString(36).slice(2, 11)}`;
      loadCustomerOverview(); renderWelcome();
    });

    // 7,923-Language Picker
    document.getElementById("open-lang-picker-btn").addEventListener("click", openLanguagePicker);
    document.getElementById("close-lang-picker").addEventListener("click", () => document.getElementById("lang-picker-modal").close());
    let pickerTimer = null;
    document.getElementById("picker-search-input").addEventListener("input", (e) => {
      clearTimeout(pickerTimer);
      pickerTimer = setTimeout(() => searchPickerLanguages(e.target.value), 160);
    });

    document.getElementById("toggle-autoplay").addEventListener("click", (e) => {
      state.autoplay = !state.autoplay;
      e.currentTarget.classList.toggle("active", state.autoplay);
      e.currentTarget.querySelector("span").textContent = state.autoplay ? "🔊 Voice On" : "🔇 Voice Off";
      if (!state.autoplay) window.VoxTelVoice.stopAudio();
    });
    document.getElementById("new-session-btn").addEventListener("click", () => {
      persistSessionId(`sess-${Math.random().toString(36).slice(2, 11)}`);
      state.handoverActive = false;
      state.seenAgentTraces.clear();
      window.VoxTelVoice.stopAudio(); renderWelcome();
    });
    document.getElementById("request-agent-btn")?.addEventListener("click", async () => {
      try {
        const ticket = await window.VoxTelAPI.requestHandover({
          customer_id: state.customerId,
          session_id: state.sessionId,
          reason: "Customer clicked Request Human Agent in Voice Care",
          detected_language: state.selectedLang !== "auto" ? state.selectedLang : "en-IN",
          user_name: state.user?.full_name || null,
          detected_intent: "human_handover",
        });
        state.handoverActive = true;
        startAgentReplyPoll();
        appendAssistantMessage({
          language: { language_code: ticket.detected_language, language_name: ticket.detected_language, confidence: 1.0 },
          intent: "human_handover",
          intent_confidence: 1.0,
          rag: { top_score: 0, documents: [] },
          entities: { ticket_code: ticket.ticket_code },
          response: {
            text: `Your request has been transferred to a live human agent (Ticket ${ticket.ticket_code}). Replies from the agent will appear right here in this conversation.`,
            provider: "handover_queue",
          },
          tts: { provider: "browser", audio_url: null },
          handover: { triggered: true, ticket_code: ticket.ticket_code, escalation_score: 0.95 },
          emergency: { detected: false },
        });
        toast(`Escalated to Agent Console: ${ticket.ticket_code}`);
        loadHandovers();
      } catch (err) {
        toast(`Handover error: ${err.message}`);
      }
    });
    document.getElementById("agent-availability-select")?.addEventListener("change", async (e) => {
      try {
        const res = await window.VoxTelAPI.setAgentStatus({ status: e.target.value });
        const dot = document.getElementById("agent-status-dot");
        if (dot) dot.style.background = res.status === "available" ? "#10b981" : res.status === "busy" ? "#f59e0b" : "#94a3b8";
        toast(`Agent status: ${res.status}`);
      } catch (err) { toast(`Status update failed: ${err.message}`); }
    });
    document.getElementById("chat-form").addEventListener("submit", (e) => {
      e.preventDefault(); sendMessage(document.getElementById("chat-input").value, "text_input", 0.98);
    });

    const micBtn = document.getElementById("mic-btn");
    const statusBox = document.getElementById("voice-status");
    const statusText = document.getElementById("voice-status-text");
    micBtn.addEventListener("click", () => {
      if (micBtn.classList.contains("recording")) { window.VoxTelVoice.stopRecognition(); return; }
      const started = window.VoxTelVoice.startRecognition({
        lang: state.selectedLang,
        onInterim: (txt) => {
          statusText.textContent = `Listening: "${txt}"`;
          document.getElementById("chat-input").value = txt;
          showSttPreview({ text: txt, lang: state.selectedLang, confidence: 0.7, source: "listening" });
        },
        onFinal: (txt, conf) => {
          showSttPreview({ text: txt, lang: state.selectedLang === "auto" ? "Detecting…" : state.selectedLang, confidence: conf, source: "Web Speech" });
          setTimeout(() => sendMessage(txt, "web_speech_api", conf), 350);
        },
        onError: (msg) => { toast(msg); micBtn.classList.remove("recording"); statusBox.hidden = true; },
        onEnd: () => { micBtn.classList.remove("recording"); statusBox.hidden = true; },
      });
      if (started) { micBtn.classList.add("recording"); statusBox.hidden = false; }
    });

    document.getElementById("audio-upload").addEventListener("change", async (e) => {
      const file = e.target.files?.[0]; if (!file) return;
      const fd = new FormData();
      fd.append("file", file); fd.append("customer_id", String(state.customerId));
      fd.append("session_id", state.sessionId); fd.append("language_hint", state.selectedLang);
      try {
        const res = await window.VoxTelAPI.uploadAudio(fd);
        if (res.transcribed && res.pipeline) {
          showSttPreview({
            text: res.stt.transcript,
            lang: res.pipeline.language?.language_name || res.pipeline.language?.language_code,
            confidence: res.stt.stt_confidence || 0.94,
            source: res.stt.source || "Gemini STT",
          });
          appendUserMessage(res.stt.transcript, res.stt.source || "gemini_transcribe_1", res.stt.stt_confidence || 0.94);
          appendAssistantMessage(res.pipeline);
          renderTrace(res.pipeline);
        }
        else toast(res.stt?.message || "Audio saved to output/audio/");
      } catch (err) { toast(`Upload failed: ${err.message}`); }
      e.target.value = "";
    });

    document.getElementById("toggle-complaint-form").addEventListener("click", () => {
      const f = document.getElementById("complaint-form"); f.hidden = !f.hidden;
    });
    document.getElementById("complaint-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const created = await window.VoxTelAPI.createComplaint({
        customer_id: state.customerId, category: document.getElementById("cmp-category").value,
        priority: document.getElementById("cmp-priority").value, subject: document.getElementById("cmp-subject").value,
        description: document.getElementById("cmp-desc").value,
      });
      toast(`Registered complaint ${created.ticket_number}`); e.target.reset(); e.target.hidden = true; loadCustomerOverview();
    });
    document.querySelectorAll("#package-filters .pill-btn").forEach((btn) => btn.addEventListener("click", () => {
      document.querySelectorAll("#package-filters .pill-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active"); state.activeCategory = btn.dataset.cat; loadPackages(state.activeCategory);
    }));
    document.getElementById("refresh-handovers-btn")?.addEventListener("click", loadHandovers);

    // --- Floating AI Copilot Drawer (interactive AI from ANY tab!) ---
    const fab = document.getElementById("ai-fab-btn");
    const drawer = document.getElementById("ai-drawer");
    const drawerMsgs = document.getElementById("ai-drawer-msgs");
    const drawerInput = document.getElementById("ai-drawer-input");
    const drawerMic = document.getElementById("ai-drawer-mic");

    async function askCopilot(text) {
      const q = (text || "").trim();
      if (!q) return;
      drawerInput.value = "";
      const u = document.createElement("div");
      u.className = "ai-drawer-bubble user";
      u.textContent = q;
      drawerMsgs.appendChild(u);
      const pending = document.createElement("div");
      pending.className = "ai-drawer-bubble bot";
      pending.textContent = "Thinking…";
      drawerMsgs.appendChild(pending);
      drawerMsgs.scrollTop = drawerMsgs.scrollHeight;
      try {
        const trace = await window.VoxTelAPI.sendChat({
          text: q,
          customer_id: state.customerId,
          session_id: state.sessionId,
          language_hint: state.selectedLang,
          source: "copilot_drawer",
          user_name: state.user?.full_name || null,
        });
        pending.textContent = trace.response?.text || "Done!";
        if (trace.tts?.audio_url) window.VoxTelVoice.playReply(trace.tts.audio_url, pending.textContent, trace.language?.language_code);
        renderTrace(trace);
        if (trace.emergency?.detected) toast(`🚨 SOS ${trace.emergency.alert?.alert_code} triggered!`);
        if (trace.handover?.triggered) loadHandovers();
      } catch (err) {
        pending.textContent = `Error: ${err.message}`;
      }
      drawerMsgs.scrollTop = drawerMsgs.scrollHeight;
    }

    fab?.addEventListener("click", () => { drawer.hidden = !drawer.hidden; if (!drawer.hidden) drawerInput?.focus(); });
    document.getElementById("ai-drawer-close")?.addEventListener("click", () => { drawer.hidden = true; });
    document.getElementById("ai-drawer-form")?.addEventListener("submit", (e) => { e.preventDefault(); askCopilot(drawerInput.value); });
    document.querySelectorAll(".drawer-chip").forEach((c) => c.addEventListener("click", () => askCopilot(c.dataset.q)));
    drawerMic?.addEventListener("click", () => {
      if (drawerMic.classList.contains("recording")) { window.VoxTelVoice.stopRecognition(); return; }
      const ok = window.VoxTelVoice.startRecognition({
        lang: state.selectedLang !== "auto" ? state.selectedLang : "en-IN",
        onInterim: (t) => { drawerInput.value = t; },
        onFinal: (t) => { askCopilot(t); },
        onError: () => drawerMic.classList.remove("recording"),
        onEnd: () => drawerMic.classList.remove("recording"),
      });
      if (ok) drawerMic.classList.add("recording");
    });
    document.getElementById("global-lang-select")?.addEventListener("change", async (e) => {
      const sel = e.target;
      const code = sel.value;
      const label = sel.options[sel.selectedIndex]?.text || code;
      await setSelectedLanguage(code, label, true);
      toast(`${window.VoxTelSiteI18n?.getString("switch_toast", "Language changed to")} ${label}`);
    });
    document.getElementById("retrain-btn")?.addEventListener("click", async () => {
      const res = await window.VoxTelAPI.retrainModules();
      toast(`Retrained intent (${Math.round(res.intent_model.cv_accuracy_mean * 100)}%) & RAG (${res.rag_index.chunk_count} chunks)`);
      loadModules();
    });
    document.getElementById("db-status-pill").addEventListener("click", showDbModal);
    document.getElementById("close-db-modal").addEventListener("click", () => document.getElementById("db-modal").close());
    document.getElementById("retry-db-init").addEventListener("click", async () => {
      const res = await window.VoxTelAPI.initDb();
      toast(res.success ? "MySQL schema initialized & seeded!" : "Check MYSQL_PASSWORD in .env");
      await loadHealth(); await loadCustomers(); await loadCustomerOverview(); showDbModal();
    });

    window.VoxTelExtras.wireEmergencyEvents(() => state.user, toast);
    window.VoxTelExtras.wireLanguageEvents();
    window.VoxTelLiveTranslator?.init({ toast, openPicker: openLanguagePicker });
    window.VoxTelRouteMap?.init({
      toast,
      getUser: () => state.user,
      getLang: () => (state.selectedLang !== "auto" ? state.selectedLang : "en-IN"),
    });
  }

  async function bootstrapAppData(initialTab) {
    renderQuickPrompts("auto");
    await loadHealth();
    await loadCustomers();
    await loadCustomerOverview();
    await loadSessionHistory();
    await loadHandovers();
    switchTab(initialTab);
  }

  async function init() {
    wireAuthEvents();
    wireAppEvents();
    loadHealth();

    const params = new URLSearchParams(window.location.search);
    if (params.get("oauth_token")) {
      window.VoxTelAPI.setToken(params.get("oauth_token"));
      window.history.replaceState({}, "", "/");
    } else if (params.get("auth_error")) {
      showAuthError(`Google Sign-In error: ${params.get("auth_error")}`);
      window.history.replaceState({}, "", "/");
    }

    // Priority 1: ?lang=<code> URL parameter (SEO/shareable links — NiceGUI discussion #5840)
    // Priority 2: saved localStorage preference
    // Priority 3: automatic browser Accept-Language / navigator.language detection
    const urlLang = params.get("lang");
    const saved = window.VoxTelSiteI18n?.getSavedLang();
    const pill = document.getElementById("detected-lang-pill");
    if (urlLang && urlLang !== "auto") {
      await setSelectedLanguage(urlLang, urlLang, true);
      if (pill) { pill.hidden = false; pill.textContent = `✓ URL lang: ${urlLang}`; }
    } else if (saved?.code && saved.code !== "auto") {
      await setSelectedLanguage(saved.code, saved.name || saved.code, true);
      if (pill) { pill.hidden = false; pill.textContent = `✓ Active: ${saved.name || saved.code}`; }
    } else if (window.VoxTelSiteI18n?.detectBrowserLanguage) {
      const detected = await window.VoxTelSiteI18n.detectBrowserLanguage();
      if (detected?.language_code && !detected.language_code.toLowerCase().startsWith("en")) {
        const lbl = `${detected.language_name} (${detected.language_code})`;
        await setSelectedLanguage(detected.language_code, lbl, true);
        if (pill) { pill.hidden = false; pill.textContent = `✓ Auto (browser): ${lbl}`; }
      }
    }

    if (window.VoxTelAPI.getToken()) {
      try {
        const res = await window.VoxTelAPI.me();
        enterApp(res.user);
        return;
      } catch (_) {
        window.VoxTelAPI.setToken("");
      }
    }
    showAuthScreen();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
