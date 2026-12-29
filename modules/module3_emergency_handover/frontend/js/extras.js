/* Extra Final-Year Project views: Auth (Google OAuth + Login/Signup), Emergency SOS Hub, 7,923+ Languages Directory */
window.VoxTelExtras = (() => {
  const { escapeHtml } = window.VoxTelViews;
  let gpsCoords = { lat: null, lng: null };
  let activeTier = 0;

  async function loadEmergencyHub(toast) {
    const data = await window.VoxTelAPI.getEmergencyDirectory();
    const grid = document.getElementById("helplines-grid");
    grid.innerHTML = (data.helplines || [])
      .map(
        (h) => `
        <div class="helpline-card hl-${escapeHtml(h.color)}">
          <strong>${escapeHtml(h.name)}</strong>
          <div class="helpline-number">${escapeHtml(h.number)}</div>
          <p class="record-sub" style="margin:0;">${escapeHtml(h.desc)}</p>
        </div>`
      )
      .join("");

    renderPhrases(data.phrases || {}, document.getElementById("sos-lang").value, toast);

    const alertsEl = document.getElementById("sos-alerts-list");
    const alerts = data.recent_alerts || [];
    alertsEl.innerHTML = alerts.length
      ? alerts
          .map(
            (a) => `
          <div class="record-card" style="border-left:4px solid #dc2626;">
            <div class="record-top">
              <strong class="mono">${escapeHtml(a.alert_code)} · ${escapeHtml(a.category.toUpperCase())} (${escapeHtml(a.helpline_number)})</strong>
              <span class="badge badge-dispatched">${escapeHtml(a.status)}</span>
            </div>
            <div class="record-sub"><strong>Reporter:</strong> ${escapeHtml(a.reporter_name)} · <strong>Lang:</strong> ${escapeHtml(a.language_code)} · <strong>GPS:</strong> ${escapeHtml(a.location_text || "Not shared")}</div>
            <div style="margin-top:4px;font-weight:600;">${escapeHtml(a.message)}</div>
          </div>`
          )
          .join("")
      : `<div class="record-sub">No SOS alerts triggered yet. Use the form above or say an emergency phrase like "ambulance help" in Voice Assistant.</div>`;

    // Store phrases for instant language switching
    window._voxtelEmergencyPhrases = data.phrases || {};
  }

  function renderPhrases(phrasesMap, langCode, toast) {
    const labels = {
      medical: "🚑 Need Ambulance",
      police: "👮 Call Police",
      fire: "🔥 Fire Emergency",
      lost: "🧭 Lost / Language Help",
    };
    const el = document.getElementById("emergency-phrases-list");
    el.innerHTML = Object.entries(phrasesMap)
      .map(([key, langs]) => {
        const text = langs[langCode] || langs["en-IN"];
        return `
          <div class="phrase-card">
            <strong>${escapeHtml(labels[key] || key)}</strong>
            <p>${escapeHtml(text)}</p>
            <button type="button" class="play-audio-btn sos-phrase-play" data-text="${escapeHtml(text)}">▶ Speak Aloud</button>
          </div>`;
      })
      .join("");

    el.querySelectorAll(".sos-phrase-play").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const txt = btn.dataset.text;
        const lang = document.getElementById("sos-lang").value;
        try {
          const tts = await window.VoxTelAPI.speakEmergency({ phrase_text: txt, language_code: lang });
          window.VoxTelVoice.playReply(tts.audio_url, txt, lang);
          toast?.("Speaking emergency message aloud…");
        } catch (_) {
          window.VoxTelVoice.playReply(null, txt, lang);
        }
      });
    });
  }

  function wireEmergencyEvents(getUser, toast) {
    document.getElementById("sos-lang").addEventListener("change", (e) => {
      if (window._voxtelEmergencyPhrases) {
        renderPhrases(window._voxtelEmergencyPhrases, e.target.value, toast);
      }
    });

    document.getElementById("share-location-btn").addEventListener("click", () => {
      const chip = document.getElementById("sos-gps-display");
      if (!navigator.geolocation) {
        toast("Geolocation is unavailable in this browser.");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          gpsCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
          chip.hidden = false;
          chip.textContent = `📍 GPS attached: ${gpsCoords.lat.toFixed(5)}, ${gpsCoords.lng.toFixed(5)}`;
          toast("GPS coordinates attached to SOS alert.");
        },
        () => {
          toast("Location permission denied; alert can still be sent without GPS.");
        }
      );
    });

    document.getElementById("sos-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const user = getUser() || {};
      const lang = document.getElementById("sos-lang").value;
      const alert = await window.VoxTelAPI.triggerSOS({
        category: document.getElementById("sos-category").value,
        message: document.getElementById("sos-message").value,
        language_code: lang,
        reporter_name: user.full_name || "Community Member",
        phone_number: user.phone_number || null,
        latitude: gpsCoords.lat,
        longitude: gpsCoords.lng,
        user_id: user.user_id || null,
      });
      toast(`🚨 SOS Alert ${alert.alert_code} dispatched (Helpline ${alert.helpline_number})!`);
      document.getElementById("sos-message").value = "";
      try {
        const tts = await window.VoxTelAPI.speakEmergency({ phrase_text: alert.spoken_phrase, language_code: lang });
        window.VoxTelVoice.playReply(tts.audio_url, alert.spoken_phrase, lang);
      } catch (_) {
        window.VoxTelVoice.playReply(null, alert.spoken_phrase, lang);
      }
      loadEmergencyHub(toast);
    });
  }

  async function loadWorldLanguages(q = "", tier = activeTier) {
    activeTier = tier;
    const data = await window.VoxTelAPI.searchLanguages(q, tier, 90);
    const s = data.stats || {};
    const statsEl = document.getElementById("lang-stats-row");
    statsEl.innerHTML = `
      <div class="lang-stat-pill"><strong>${(s.total_languages || 0).toLocaleString()}</strong><span>Total ISO 639-3</span></div>
      <div class="lang-stat-pill"><strong>${s.tier_1_neural_voice_nlg || 0}</strong><span>Tier 1 Neural</span></div>
      <div class="lang-stat-pill"><strong>${s.tier_2_translate_relay || 0}</strong><span>Tier 2 Relay</span></div>
      <div class="lang-stat-pill"><strong>${(s.tier_3_iso639_registry || 0).toLocaleString()}</strong><span>Tier 3 Registry</span></div>
    `;
    document.getElementById("lang-results-meta").textContent =
      `Showing ${data.items.length} of ${data.total_matches.toLocaleString()} matching languages (${s.standard || "ISO 639-3"}).`;
    document.getElementById("world-languages-grid").innerHTML = (data.items || [])
      .map(
        (l) => `
        <div class="wlang-card wlang-tier-${l.tier}">
          <div class="record-top">
            <span class="wlang-name">${escapeHtml(l.name)}</span>
            <span class="mono chip-muted">${escapeHtml(l.alpha_3 || l.code)}</span>
          </div>
          <div class="wlang-meta">Tier ${l.tier} · ${escapeHtml(l.tier_label)}</div>
        </div>`
      )
      .join("");
  }

  function wireLanguageEvents() {
    let timer = null;
    document.getElementById("lang-search-input").addEventListener("input", (e) => {
      clearTimeout(timer);
      timer = setTimeout(() => loadWorldLanguages(e.target.value, activeTier), 180);
    });
    document.querySelectorAll("#lang-tier-filters .pill-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#lang-tier-filters .pill-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        const q = document.getElementById("lang-search-input").value;
        loadWorldLanguages(q, Number(btn.dataset.tier));
      });
    });
  }

  return { loadEmergencyHub, wireEmergencyEvents, loadWorldLanguages, wireLanguageEvents };
})();

/* ============================================================
   INLINE DOCUMENT TRANSLATOR — tab functionality
   ============================================================ */
window.VoxTelDocTab = (() => {
  let selectedFile = null;

  function init() {
    const dropzone  = document.getElementById("doc-dropzone");
    const fileInput = document.getElementById("doc-file-input");
    const btn       = document.getElementById("doc-translate-btn");
    if (!dropzone) return;

    // File input change
    fileInput.addEventListener("change", () => {
      if (fileInput.files[0]) selectFile(fileInput.files[0]);
    });

    // Drag & drop
    dropzone.addEventListener("dragover",  e => { e.preventDefault(); dropzone.classList.add("drag-over"); });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag-over"));
    dropzone.addEventListener("drop", e => {
      e.preventDefault();
      dropzone.classList.remove("drag-over");
      if (e.dataTransfer.files[0]) selectFile(e.dataTransfer.files[0]);
    });

    // Translate button
    btn.addEventListener("click", runTranslate);
  }

  function selectFile(file) {
    selectedFile = file;
    const nameEl = document.getElementById("doc-file-name");
    nameEl.textContent = "✅ " + file.name + "  (" + (file.size / 1024).toFixed(1) + " KB)";
    nameEl.hidden = false;
    document.getElementById("doc-translate-btn").disabled = false;
  }

  async function runTranslate() {
    if (!selectedFile) return;
    const btn      = document.getElementById("doc-translate-btn");
    const progress = document.getElementById("doc-progress");
    const fill     = document.getElementById("doc-progress-fill");
    const label    = document.getElementById("doc-progress-label");
    const body     = document.getElementById("doc-results-body");
    const badge    = document.getElementById("doc-result-badge");

    const targetLang = document.getElementById("doc-target-lang").value;
    const sourceLang = document.getElementById("doc-source-lang").value;
    const formats    = [...document.querySelectorAll(".doc-fmt-chip input:checked")].map(i => i.value);

    btn.disabled = true;
    progress.hidden = false;
    body.innerHTML = "";

    // Animate progress
    const steps = [
      [15, "📤 Uploading file…"],
      [40, "🔍 Extracting text with OCR…"],
      [70, "🌐 Translating to " + targetLang + "…"],
      [90, "📄 Generating output files…"],
    ];
    for (const [pct, msg] of steps) {
      fill.style.width = pct + "%";
      label.textContent = msg;
      await new Promise(r => setTimeout(r, 600));
    }

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("source_language", sourceLang);
      formData.append("target_languages", JSON.stringify([targetLang]));
      formData.append("output_formats", JSON.stringify(formats.length ? formats : ["pdf"]));

      const res = await fetch("/api/document/upload", { method: "POST", body: formData });
      const data = await res.json();

      fill.style.width = "100%";
      label.textContent = "✅ Done!";

      if (data.success !== false) {
        badge.textContent = "✅ Translated";
        badge.hidden = false;
        renderResult(data, targetLang, formats);
      } else {
        body.innerHTML = renderError(data.error || "Translation failed");
      }
    } catch (err) {
      fill.style.width = "100%";
      label.textContent = "❌ Error";
      body.innerHTML = renderError(err.message);
    }

    btn.disabled = false;
    setTimeout(() => { progress.hidden = true; fill.style.width = "0%"; }, 3000);
  }

  function renderResult(data, lang, formats) {
    const body = document.getElementById("doc-results-body");
    const docId = data.document_id || "doc";
    const text  = data.extracted_text || data.translations?.[0]?.translated_text || "Translation complete.";
    const preview = text.length > 200 ? text.slice(0, 200) + "…" : text;

    const dlBtns = formats.map(f =>
      `<button class="doc-dl-btn" onclick="window.open('/api/document/${docId}/download/${docId}.${f}')">⬇ ${f.toUpperCase()}</button>`
    ).join("");

    body.innerHTML = `
      <div class="doc-result-item">
        <div class="doc-result-lang">🌐 Translated → ${lang}</div>
        <div class="doc-result-text">${preview}</div>
        <div class="doc-result-actions">
          ${dlBtns}
          <button class="doc-dl-btn" onclick="window.open('/document-translator')">🔗 Full View</button>
        </div>
      </div>`;
  }

  function renderError(msg) {
    return `<div class="doc-results-empty" style="color:#f87171">
      ❌ ${msg}<br/><br/>
      <a href="/document-translator" target="_blank" style="color:#a5b4fc">Try the full translator →</a>
    </div>`;
  }

  return { init };
})();
