/* Live Voice-to-Voice Translator Controller (Any Source Language -> Any of 7,923 Target Languages + Neural Speech) */
window.VoxTelLiveTranslator = (() => {
  const { escapeHtml } = window.VoxTelViews;
  let lastResult = null;
  let history = [];
  let toastFn = () => {};
  let openPickerFn = null;

  function ensureOption(selectEl, code, label) {
    if (![...selectEl.options].some((o) => o.value === code)) {
      const opt = document.createElement("option");
      opt.value = code;
      opt.textContent = label || code;
      selectEl.insertBefore(opt, selectEl.firstChild);
    }
    selectEl.value = code;
  }

  async function doTranslate() {
    const srcEl = document.getElementById("tr-source-input");
    const outEl = document.getElementById("tr-target-output");
    const srcSel = document.getElementById("tr-source-select");
    const tgtSel = document.getElementById("tr-target-select");
    const detBadge = document.getElementById("tr-source-detected");
    const engBadge = document.getElementById("tr-engine-badge");
    const speakBtn = document.getElementById("tr-speak-target-btn");
    const copyBtn = document.getElementById("tr-copy-btn");

    const text = (srcEl.value || "").trim();
    if (!text) {
      toastFn("Speak or type something to translate.");
      return;
    }

    outEl.innerHTML = `<span class="tr-placeholder">Translating…</span>`;
    speakBtn.disabled = true;
    copyBtn.disabled = true;

    try {
      // Auto-detect source language first if set to "auto"
      let sourceCode = srcSel.value;
      if (sourceCode === "auto") {
        try {
          const det = await window.VoxTelAPI.request("/api/languages/detect", {
            method: "POST",
            body: JSON.stringify({ text, language_hint: "auto" }),
          });
          detBadge.hidden = false;
          detBadge.textContent = `✓ ${det.language_name} (${Math.round((det.confidence || 0.9) * 100)}%)`;
          sourceCode = det.language_code || "auto";
        } catch (_) {}
      } else {
        detBadge.hidden = true;
      }

      const targetCode = tgtSel.value;
      const autoSpeak = document.getElementById("tr-autospeak-chk").checked;
      const res = await window.VoxTelAPI.request("/api/translate", {
        method: "POST",
        body: JSON.stringify({
          text,
          source_code: sourceCode,
          target_code: targetCode,
          speak: true,
        }),
      });

      lastResult = res;
      outEl.textContent = res.translated_text || text;
      engBadge.hidden = false;
      const isoTag = res.alpha_3 ? ` (${res.alpha_3})` : "";
      const engLabel = (res.engine || "LLM").replace(/^cache:/, "Cached · ");
      engBadge.textContent = `✓ ${res.target_name}${isoTag} · ${engLabel} · ${res.tts?.provider || "TTS"}`;
      speakBtn.disabled = false;
      copyBtn.disabled = false;

      if (autoSpeak && res.translated_text) {
        window.VoxTelVoice.playReply(res.tts?.audio_url, res.translated_text, res.target_code);
      }

      // Add to bilingual conversation history
      history.unshift({
        source: text,
        sourceLang: detBadge.hidden ? srcSel.options[srcSel.selectedIndex]?.text : detBadge.textContent.replace("✓ ", ""),
        target: res.translated_text,
        targetLang: res.target_name,
        targetCode: res.target_code,
        audioUrl: res.tts?.audio_url,
      });
      renderHistory();
    } catch (err) {
      outEl.innerHTML = `<span class="tr-placeholder" style="color:#b91c1c;">Translation error: ${escapeHtml(err.message)}</span>`;
      toastFn(`Translation failed: ${err.message}`);
    }
  }

  function renderHistory() {
    const card = document.getElementById("tr-history-card");
    const list = document.getElementById("tr-history-list");
    card.hidden = !history.length;
    list.innerHTML = history
      .slice(0, 12)
      .map(
        (h, i) => `
        <div class="tr-hist-row">
          <div><small>${escapeHtml(h.sourceLang)}</small>${escapeHtml(h.source)}</div>
          <span aria-hidden="true" style="color:#6366f1;font-weight:800;">→</span>
          <div class="tr-hist-target"><small>${escapeHtml(h.targetLang)}</small>${escapeHtml(h.target)}</div>
          <button type="button" class="play-audio-btn tr-hist-play" data-idx="${i}">▶ Play</button>
        </div>`
      )
      .join("");
    list.querySelectorAll(".tr-hist-play").forEach((b) =>
      b.addEventListener("click", () => {
        const item = history[Number(b.dataset.idx)];
        if (item) window.VoxTelVoice.playReply(item.audioUrl, item.target, item.targetCode);
      })
    );
  }

  function init({ toast, openPicker }) {
    toastFn = toast || toastFn;
    openPickerFn = openPicker;

    const modeTr = document.getElementById("mode-translator-btn");
    const modeAi = document.getElementById("mode-ai-care-btn");
    const trPanel = document.getElementById("live-translator-panel");
    const aiGrid = document.getElementById("ai-care-grid");

    modeTr?.addEventListener("click", () => {
      modeTr.classList.add("active"); modeAi.classList.remove("active");
      modeTr.setAttribute("aria-selected", "true"); modeAi.setAttribute("aria-selected", "false");
      trPanel.hidden = false; aiGrid.hidden = true;
    });
    modeAi?.addEventListener("click", () => {
      modeAi.classList.add("active"); modeTr.classList.remove("active");
      modeAi.setAttribute("aria-selected", "true"); modeTr.setAttribute("aria-selected", "false");
      aiGrid.hidden = false; trPanel.hidden = true;
    });

    const srcInput = document.getElementById("tr-source-input");
    const srcSel = document.getElementById("tr-source-select");
    const tgtSel = document.getElementById("tr-target-select");
    const micBtn = document.getElementById("tr-mic-btn");
    const micLabel = document.getElementById("tr-mic-label");

    document.getElementById("tr-go-btn")?.addEventListener("click", doTranslate);
    srcInput?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        doTranslate();
      }
    });

    micBtn?.addEventListener("click", () => {
      if (micBtn.classList.contains("recording")) {
        window.VoxTelVoice.stopRecognition();
        return;
      }
      const recLang = srcSel.value === "auto" ? "en-IN" : srcSel.value;
      const ok = window.VoxTelVoice.startRecognition({
        lang: recLang,
        onInterim: (t) => { srcInput.value = t; },
        onFinal: (t) => {
          srcInput.value = t;
          doTranslate();
        },
        onError: (msg) => {
          toastFn(msg);
          micBtn.classList.remove("recording");
          micBtn.setAttribute("aria-pressed", "false");
          micLabel.textContent = "Speak Source Language";
        },
        onEnd: () => {
          micBtn.classList.remove("recording");
          micBtn.setAttribute("aria-pressed", "false");
          micLabel.textContent = "Speak Source Language";
        },
      });
      if (ok) {
        micBtn.classList.add("recording");
        micBtn.setAttribute("aria-pressed", "true");
        micLabel.textContent = "Listening… tap to stop";
      }
    });

    document.getElementById("tr-swap-btn")?.addEventListener("click", () => {
      const oldSrc = srcSel.value === "auto" ? "en-IN" : srcSel.value;
      const oldTgt = tgtSel.value;
      const oldTgtText = tgtSel.options[tgtSel.selectedIndex]?.text || oldTgt;
      const oldSrcText = srcSel.value === "auto" ? "English (India)" : srcSel.options[srcSel.selectedIndex]?.text || oldSrc;
      ensureOption(srcSel, oldTgt, oldTgtText);
      ensureOption(tgtSel, oldSrc, oldSrcText);
      if (lastResult?.translated_text) {
        srcInput.value = lastResult.translated_text;
        doTranslate();
      }
    });

    document.getElementById("tr-speak-target-btn")?.addEventListener("click", () => {
      if (!lastResult) return;
      window.VoxTelVoice.playReply(lastResult.tts?.audio_url, lastResult.translated_text, lastResult.target_code);
    });

    document.getElementById("tr-copy-btn")?.addEventListener("click", async () => {
      if (!lastResult?.translated_text) return;
      try {
        await navigator.clipboard.writeText(lastResult.translated_text);
        toastFn("Copied translation!");
      } catch (_) {}
    });

    // Also allow clicking any 7,923-language card label via live_translator fallback message
    document.getElementById("tr-clear-btn")?.addEventListener("click", () => {
      srcInput.value = "";
      document.getElementById("tr-target-output").innerHTML = `<span class="tr-placeholder">${escapeHtml(window.VoxTelSiteI18n?.getString("tr_output_ph") || "Your translated text & voice output will appear here instantly…")}</span>`;
      document.getElementById("tr-source-detected").hidden = true;
      document.getElementById("tr-engine-badge").hidden = true;
      document.getElementById("tr-speak-target-btn").disabled = true;
      document.getElementById("tr-copy-btn").disabled = true;
      lastResult = null;
    });

    document.getElementById("tr-clear-history")?.addEventListener("click", () => {
      history = [];
      renderHistory();
    });

    document.querySelectorAll(".tr-phrase").forEach((btn) =>
      btn.addEventListener("click", () => {
        srcInput.value = btn.dataset.text;
        doTranslate();
      })
    );

    // Browse ALL 7,923 languages for Source or Target
    document.getElementById("tr-source-browse")?.addEventListener("click", () => {
      openPickerFn?.((code, label) => {
        ensureOption(srcSel, code, label);
        toastFn(`Source language: ${label}`);
      });
    });
    document.getElementById("tr-target-browse")?.addEventListener("click", () => {
      openPickerFn?.((code, label) => {
        ensureOption(tgtSel, code, label);
        toastFn(`Target language: ${label}`);
        if (srcInput.value.trim()) doTranslate();
      });
    });
  }

  return { init, doTranslate };
})();
