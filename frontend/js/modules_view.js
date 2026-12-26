/* Module Outputs Explorer & Human-Agent Handover Console renderer */
window.VoxTelViews = (() => {
  function fmtBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function renderModules(modules, onSelectFile) {
    const container = document.getElementById("modules-grid");
    container.innerHTML = "";
    const labels = {
      module1_voice_ai: "Module 1 · Voice AI & 7,923 Languages (STT, Intent, RAG, LLM, TTS, Traces)",
      module2_database_auth: "Module 2 · MySQL 8.0 Database & Auth (Login, Signup, Google OAuth)",
      module3_emergency_handover: "Module 3 · Emergency SOS Hub & Human-Agent Handover",
    };

    modules.forEach((mod) => {
      const card = document.createElement("div");
      card.className = "mod-card";
      const fileButtons = mod.files.length
        ? mod.files
            .map(
              (f) => `
              <button type="button" class="mod-file-btn" data-mod="${escapeHtml(mod.module)}" data-path="${escapeHtml(f.relative_path)}">
                <span class="mono">${escapeHtml(f.relative_path)}</span>
                <span>${fmtBytes(f.size_bytes)}</span>
              </button>`
            )
            .join("")
        : `<div class="record-sub">No output files yet — send a query to generate artifacts.</div>`;

      card.innerHTML = `
        <div class="mod-card-head">
          <strong>${escapeHtml(labels[mod.module] || mod.module)}</strong>
          <span class="chip-muted mono">${mod.file_count} files</span>
        </div>
        <div class="mod-path mono">${escapeHtml(mod.output_dir)}</div>
        <div class="mod-files">${fileButtons}</div>
      `;
      card.querySelectorAll(".mod-file-btn").forEach((btn) => {
        btn.addEventListener("click", () => onSelectFile(btn.dataset.mod, btn.dataset.path));
      });
      container.appendChild(card);
    });
  }

  function renderHandovers(tickets, onUpdate) {
    const badge = document.getElementById("handover-count-badge");
    const pendingCount = tickets.filter((t) => t.status !== "resolved").length;
    badge.textContent = String(pendingCount);
    badge.hidden = pendingCount === 0;

    const list = document.getElementById("handover-list");
    if (!tickets.length) {
      list.innerHTML = `
        <div class="surface-card">
          <h2>No escalated tickets yet</h2>
          <p class="page-sub">Try asking for a human agent or reporting a billing overcharge in Voice Assistant to trigger an automatic handover ticket.</p>
        </div>`;
      return;
    }

    list.innerHTML = "";
    tickets.forEach((t) => {
      const card = document.createElement("article");
      card.className = `ho-card ${t.status === "resolved" ? "resolved" : ""}`;
      const transcriptHtml = (t.transcript_json || [])
        .map((m) => `<div><strong>${escapeHtml(m.role)}:</strong> ${escapeHtml(m.text)}</div>`)
        .join("");
      card.innerHTML = `
        <div class="record-top">
          <strong class="mono">${escapeHtml(t.ticket_code)}</strong>
          <div>
            <span class="badge badge-${escapeHtml(t.priority)}">${escapeHtml(t.priority)}</span>
            <span class="badge badge-${escapeHtml(t.status)}">${escapeHtml(t.status.replace("_", " "))}</span>
          </div>
        </div>
        <div class="record-sub">
          <strong>Queue:</strong> ${escapeHtml(t.queue_name)} ·
          <strong>Lang:</strong> <span class="mono">${escapeHtml(t.detected_language)}</span> ·
          <strong>Score:</strong> <span class="mono">${Number(t.escalation_score).toFixed(2)}</span>
        </div>
        <div>${escapeHtml(t.conversation_summary)}</div>
        <div class="ho-transcript">${transcriptHtml || "<em>No transcript captured</em>"}</div>
        <div class="ho-actions">
          <input type="text" class="ho-agent-input" placeholder="Agent name" value="${escapeHtml(t.assigned_agent || "")}" aria-label="Assigned agent name" />
          <select class="ho-status-select" aria-label="Ticket status">
            <option value="pending" ${t.status === "pending" ? "selected" : ""}>Pending</option>
            <option value="in_progress" ${t.status === "in_progress" ? "selected" : ""}>In Progress</option>
            <option value="resolved" ${t.status === "resolved" ? "selected" : ""}>Resolved</option>
          </select>
          <button type="button" class="btn-primary btn-sm ho-save-btn">Update</button>
        </div>
      `;
      card.querySelector(".ho-save-btn").addEventListener("click", () => {
        const assigned_agent = card.querySelector(".ho-agent-input").value.trim() || "Agent Meera";
        const status = card.querySelector(".ho-status-select").value;
        onUpdate(t.ticket_code, { status, assigned_agent, agent_note: `Updated via Agent Console by ${assigned_agent}` });
      });
      list.appendChild(card);
    });
  }

  return { renderModules, renderHandovers, escapeHtml };
})();
