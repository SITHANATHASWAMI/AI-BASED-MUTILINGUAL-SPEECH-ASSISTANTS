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
   INLINE DOCUMENT TRANSLATOR — tab functionality (fixed API & sharing)
   ============================================================ */
window.VoxTelDocTab = (() => {
  let selectedFile = null;

  function escapeHtml(str) {
    if (window.VoxTelViews?.escapeHtml) return window.VoxTelViews.escapeHtml(str);
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function tr(key, fallback) {
    return window.VoxTelSiteI18n?.getString(key, fallback) || fallback;
  }

  function init() {
    const dropzone  = document.getElementById("doc-dropzone");
    const fileInput = document.getElementById("doc-file-input");
    const btn       = document.getElementById("doc-translate-btn");
    if (!dropzone || dropzone.dataset.bound === "1") return;
    dropzone.dataset.bound = "1";

    // Keyboard access on drop zone
    dropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
      }
    });

    // File input change
    fileInput.addEventListener("change", () => {
      if (fileInput.files[0]) selectFile(fileInput.files[0]);
    });

    // Drag & drop
    dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("drag-over"); });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag-over"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("drag-over");
      if (e.dataTransfer.files[0]) selectFile(e.dataTransfer.files[0]);
    });

    // Translate button
    btn.addEventListener("click", runTranslate);
  }

  function selectFile(file) {
    if (file.size > 10 * 1024 * 1024) {
      const body = document.getElementById("doc-results-body");
      if (body) body.innerHTML = renderError("File exceeds 10 MB limit. Please upload a smaller file.");
      return;
    }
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
    const formats    = [...document.querySelectorAll(".doc-fmt-chip input:checked")].map((i) => i.value);
    const activeFormats = formats.length ? formats : ["pdf"];

    btn.disabled = true;
    progress.hidden = false;
    badge.hidden = true;
    body.innerHTML = "";
    fill.style.width = "30%";
    label.textContent = tr("doc_processing", "🔍 Extracting text & translating with Gemini AI…");

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("source_language", sourceLang);
      // FastAPI expects comma-separated strings (NOT JSON arrays)
      formData.append("target_languages", targetLang);
      formData.append("output_formats", activeFormats.join(","));
      formData.append("preserve_layout", "true");
      formData.append("ocr_engine", "gemini");

      const res = await fetch("/api/document/upload", { method: "POST", body: formData });
      const data = await res.json();

      fill.style.width = "100%";
      if (!res.ok || data.success === false) {
        label.textContent = "❌ Error";
        body.innerHTML = renderError(data.detail || data.error || ("HTTP " + res.status));
      } else {
        label.textContent = "✅ " + tr("doc_done", "Translation complete!");
        badge.textContent = "✅ " + tr("doc_badge_ok", "Translated");
        badge.hidden = false;
        renderResult(data, targetLang);
      }
    } catch (err) {
      fill.style.width = "100%";
      label.textContent = "❌ Error";
      body.innerHTML = renderError(err.message);
    } finally {
      btn.disabled = false;
      setTimeout(() => { progress.hidden = true; fill.style.width = "0%"; }, 2600);
    }
  }

  function triggerBlobDownload(fileObj, docId) {
    if (fileObj.data_base64) {
      const bin = atob(fileObj.data_base64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const blob = new Blob([bytes], { type: fileObj.mime_type || "application/octet-stream" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fileObj.filename || `translated.${fileObj.format || "txt"}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      return;
    }
    const a = document.createElement("a");
    a.href = fileObj.url || `/api/document/${encodeURIComponent(docId)}/download/${encodeURIComponent(fileObj.filename)}`;
    a.download = fileObj.filename || "";
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function openUnicodePrintPdf(title, langCode, translatedText) {
    const win = window.open("", "_blank", "width=880,height=720");
    if (!win) {
      alert("Please allow pop-ups to save a Unicode PDF.");
      return;
    }
    const safeTitle = escapeHtml(title || "Translated Document");
    const safeBody = escapeHtml(translatedText || "");
    win.document.write(`<!DOCTYPE html><html lang="${escapeHtml((langCode || "en").split("-")[0])}"><head><meta charset="utf-8"><title>${safeTitle}</title>
<style>body{font-family:"Nirmala UI","Noto Sans Tamil","Noto Sans Devanagari","Noto Sans Telugu","Noto Sans Kannada","Noto Sans Bengali","Segoe UI",sans-serif;margin:32px;color:#111834;line-height:1.7}
h1{font-size:20px;color:#312e81;border-bottom:2px solid #e0e7ff;padding-bottom:8px;margin-bottom:16px}
pre{white-space:pre-wrap;font-family:inherit;font-size:13.5px}
.bar{margin-bottom:18px}.bar button{padding:8px 16px;background:#4f46e5;color:#fff;border:0;border-radius:8px;font-weight:700;cursor:pointer}
@media print{.bar{display:none}}</style></head><body>
<div class="bar"><button onclick="window.print()">🖨 Print / Save as PDF</button></div>
<h1>${safeTitle} (${escapeHtml(langCode || "")})</h1><pre>${safeBody}</pre></body></html>`);
    win.document.close();
  }

  function renderResult(data, lang) {
    const body = document.getElementById("doc-results-body");
    const badge = document.getElementById("doc-result-badge");
    const docId = data.document_id;
    const trObj = (data.translations || [])[0] || {};
    if (!trObj.success) {
      badge.textContent = "❌ Failed";
      badge.hidden = false;
      body.innerHTML = renderError(trObj.error || data.error || "Translation failed for this document.");
      return;
    }

    const translated = trObj.translated_text || "";
    const original = data.extracted_preview || "";
    const files = trObj.files || [];
    const jpgFile = files.find((f) => f.format === "jpg" && f.data_base64);
    const chunksInfo = trObj.chunks_total > 1 ? ` · Sections: <strong>${trObj.chunks_translated}/${trObj.chunks_total}</strong>` : "";
    const engineInfo = trObj.engine_used ? ` · Engine: <strong>${escapeHtml(trObj.engine_used)}</strong>` : "";
    const layoutBadge = trObj.layout_preserved ? ` · <strong>Layout Preserved</strong>` : "";
    const warnHtml = trObj.layout_warning
      ? `<div class="doc-layout-warn">⚠️ ${escapeHtml(trObj.layout_warning)}</div>`
      : "";
    const dlBtns = files.map((f, idx) =>
      `<button type="button" class="doc-dl-btn" data-dl-idx="${idx}">⬇ ${escapeHtml((f.format || "file").toUpperCase())}</button>`
    ).join("");
    const previewImgHtml = jpgFile
      ? `<img class="doc-img-preview" src="data:${escapeHtml(jpgFile.mime_type || "image/jpeg")};base64,${jpgFile.data_base64}" alt="Translated layout preview" />`
      : "";

    body.innerHTML = `
      <div class="doc-result-item">
        <div class="doc-result-lang">🌐 ${escapeHtml(tr("doc_translated_to", "Translated →"))} ${escapeHtml(trObj.language || lang)}</div>
        <div class="doc-result-meta">OCR: <strong>${Math.round((data.ocr_confidence || 0) * 100)}%</strong> · ${escapeHtml(tr("doc_pages", "Pages"))}: <strong>${data.page_count || 1}</strong> · ${escapeHtml(tr("doc_words", "Words"))}: <strong>${trObj.word_count || data.word_count || 0}</strong>${chunksInfo}${engineInfo}${layoutBadge}</div>
        ${warnHtml}
        <div class="doc-view-toggle" style="display:flex;gap:6px;margin-bottom:8px;flex-wrap:wrap;">
          ${jpgFile ? `<button type="button" class="doc-dl-btn" id="doc-tab-img" style="background:#4f46e5;color:#fff;border-color:#4f46e5;">🖼 Layout</button>` : ""}
          <button type="button" class="doc-dl-btn" id="doc-tab-trans" ${jpgFile ? "" : `style="background:#4f46e5;color:#fff;border-color:#4f46e5;"`}>Translated</button>
          ${original ? `<button type="button" class="doc-dl-btn" id="doc-tab-orig">Original</button>` : ""}
          <button type="button" class="doc-dl-btn" id="doc-copy-btn">📋 Copy</button>
        </div>
        <div class="doc-result-text" id="doc-preview-box">${jpgFile ? previewImgHtml : escapeHtml(translated)}</div>
        <div class="doc-result-actions">
          ${dlBtns}
          <button type="button" class="doc-dl-btn doc-dl-share" data-doc-share="qr">📱 ${escapeHtml(tr("doc_share_qr", "QR & Link"))}</button>
          <button type="button" class="doc-dl-btn doc-dl-share" data-doc-share="whatsapp">💬 WhatsApp</button>
        </div>
        <div id="doc-inline-share"></div>
      </div>`;

    body.querySelectorAll("[data-dl-idx]").forEach((btn) => {
      btn.addEventListener("click", () => triggerBlobDownload(files[Number(btn.dataset.dlIdx)], docId));
    });
    document.getElementById("doc-copy-btn")?.addEventListener("click", (e) => {
      navigator.clipboard?.writeText(translated).then(() => {
        e.currentTarget.textContent = "✅ Copied";
        setTimeout(() => { e.currentTarget.textContent = "📋 Copy"; }, 1800);
      });
    });
    const box = document.getElementById("doc-preview-box");
    const tabI = document.getElementById("doc-tab-img");
    const tabT = document.getElementById("doc-tab-trans");
    const tabO = document.getElementById("doc-tab-orig");
    function setTabActive(activeBtn) {
      [tabI, tabT, tabO].forEach((b) => {
        if (!b) return;
        if (b === activeBtn) {
          b.style.background = "#4f46e5"; b.style.color = "#fff"; b.style.borderColor = "#4f46e5";
        } else {
          b.style.background = ""; b.style.color = ""; b.style.borderColor = "";
        }
      });
    }
    tabI?.addEventListener("click", () => {
      box.innerHTML = previewImgHtml;
      setTabActive(tabI);
    });
    tabT?.addEventListener("click", () => {
      box.textContent = translated;
      setTabActive(tabT);
    });
    tabO?.addEventListener("click", () => {
      box.textContent = original;
      setTabActive(tabO);
    });

    body.querySelectorAll("[data-doc-share]").forEach((sbtn) => {
      sbtn.addEventListener("click", async () => {
        const out = document.getElementById("doc-inline-share");
        const method = sbtn.dataset.docShare;
        out.innerHTML = `<div class="doc-share-box">${escapeHtml(tr("doc_share_wait", "Generating share link…"))}</div>`;
        try {
          const sr = await fetch(`/api/document/${encodeURIComponent(docId)}/share`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ document_id: docId, method, language_code: trObj.language || lang }),
          });
          const sd = await sr.json();
          if (!sr.ok || !sd.success) throw new Error(sd.detail || sd.error || "Share failed");
          const prettyUrl = sd.share_url.replace("/api/document/shared/", "/shared/");
          if (method === "whatsapp" && sd.whatsapp_url) window.open(sd.whatsapp_url, "_blank");
          if (method === "qr") navigator.clipboard?.writeText(prettyUrl).catch(() => {});
          out.innerHTML = `
            <div class="doc-share-box">
              <div><strong>${escapeHtml(tr("doc_share_link_lbl", "Share Link"))}:</strong> <a href="${escapeHtml(prettyUrl)}" target="_blank">${escapeHtml(prettyUrl)}</a></div>
              ${sd.qr_code_url ? `<img src="${escapeHtml(sd.qr_code_url)}" alt="QR Code" />` : ""}
            </div>`;
        } catch (err) {
          out.innerHTML = `<div class="doc-share-box doc-share-err">❌ ${escapeHtml(err.message)}</div>`;
        }
      });
    });
  }

  function renderError(msg) {
    return `<div class="doc-results-empty doc-error">
      ❌ ${escapeHtml(msg)}<br/><br/>
      <a href="/document-translator" target="_blank">Open full translator →</a>
    </div>`;
  }

  return { init };
})();
