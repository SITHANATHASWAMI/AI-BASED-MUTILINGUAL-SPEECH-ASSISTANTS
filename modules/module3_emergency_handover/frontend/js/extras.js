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
