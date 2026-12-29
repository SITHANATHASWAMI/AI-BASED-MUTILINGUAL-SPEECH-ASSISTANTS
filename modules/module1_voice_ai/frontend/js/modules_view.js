/* Module Outputs Explorer & End-to-End Human-Agent Handover Console renderer */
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
    if (!container) return;
    container.innerHTML = "";
    const labels = {
      module1_voice_ai: "Module 1 · Voice AI (STT, Lang/Intent, RAG, Gemini LLM, TTS, Traces)",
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

  function renderHandovers(tickets, { onUpdate, onReply, defaultAgent = "Agent Meera" } = {}) {
    const badge = document.getElementById("handover-count-badge");
    const openCount = tickets.filter((t) => t.status === "pending" || t.status === "in_progress").length;
    if (badge) {
      badge.textContent = String(openCount);
      badge.hidden = openCount === 0;
    }

    const list = document.getElementById("handover-list");
    if (!list) return;
    if (!tickets.length) {
      list.innerHTML = `
        <div class="surface-card">
          <h2>No escalated tickets yet</h2>
          <p class="page-sub">Click <strong>👤 Request Human Agent</strong> in Voice Care, ask for a live agent, or report a billing overcharge to create a handover ticket with full transcript.</p>
        </div>`;
      return;
    }

    list.innerHTML = "";
    tickets.forEach((t) => {
      const card = document.createElement("article");
      card.className = `ho-card ${t.status === "resolved" || t.status === "rejected" ? "resolved" : ""}`;
      const visibleTurns = (t.transcript_json || []).filter((m) => m && m.role !== "system_meta");
      const transcriptHtml = visibleTurns
        .map((m) => {
          const isAgent = m.role === "agent";
          const sender = isAgent ? escapeHtml(m.agent_name || "Agent") : escapeHtml(m.role);
          return `<div class="${isAgent ? "ho-agent-msg" : ""}"><strong>${sender}:</strong> ${escapeHtml(m.text)}</div>`;
        })
        .join("");

      const statusText =
        t.status === "in_progress"
          ? "Accepted · In Progress"
          : t.status === "pending"
            ? "Pending Transfer"
            : (t.status || "pending").replace("_", " ");
      card.innerHTML = `
        <div class="record-top">
          <div>
            <strong class="mono">${escapeHtml(t.ticket_code)}</strong>
            <span class="chip-muted mono" style="margin-left:6px;">${escapeHtml(t.detected_language)}</span>
          </div>
          <div>
            <span class="badge badge-${escapeHtml(t.priority)}">${escapeHtml(t.priority)}</span>
            <span class="badge badge-${escapeHtml(t.status)}">${escapeHtml(statusText)}</span>
          </div>
        </div>
        <div class="ho-meta-grid">
          <div><small>Customer</small><strong>${escapeHtml(t.customer_name || "Customer")}</strong></div>
          <div><small>Phone</small><strong class="mono">${escapeHtml(t.customer_phone || "N/A")}</strong></div>
          <div><small>Detected Intent</small><strong class="mono">${escapeHtml(t.detected_intent || "human_handover")} (${Math.round(Number(t.intent_confidence || 0) * 100)}%)</strong></div>
          <div><small>Escalation Score</small><strong class="mono">${Number(t.escalation_score || 0).toFixed(2)} · ${escapeHtml(t.queue_name)}</strong></div>
        </div>
        <div class="record-sub"><strong>Reason:</strong> ${escapeHtml(t.reason || t.conversation_summary)}</div>
        <div class="ho-transcript">${transcriptHtml || "<em>No transcript captured</em>"}</div>
        <div class="ho-quick-btns">
          <button type="button" class="btn-secondary btn-sm ho-accept-btn" data-action="in_progress">✓ Accept</button>
          <button type="button" class="btn-secondary btn-sm ho-reject-btn" data-action="rejected">✕ Reject</button>
          <button type="button" class="btn-secondary btn-sm ho-resolve-btn" data-action="resolved">✓ Mark Resolved</button>
        </div>
        <div class="ho-reply-row">
          <input type="text" class="ho-agent-input" placeholder="Agent name" value="${escapeHtml(t.assigned_agent || defaultAgent)}" aria-label="Assigned agent name" style="max-width:140px;" />
          <input type="text" class="ho-reply-input" placeholder="Reply directly into customer's conversation…" aria-label="Reply to customer" />
          <button type="button" class="btn-primary btn-sm ho-reply-btn">Send Reply</button>
        </div>
      `;

      const agentInput = card.querySelector(".ho-agent-input");
      const replyInput = card.querySelector(".ho-reply-input");

      card.querySelectorAll("[data-action]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const st = btn.dataset.action;
          const ag = agentInput.value.trim() || defaultAgent;
          onUpdate?.(t.ticket_code, { status: st, assigned_agent: ag, agent_note: `${st} by ${ag}` });
        });
      });

      const sendReply = () => {
        const msg = replyInput.value.trim();
        if (!msg) return;
        const ag = agentInput.value.trim() || defaultAgent;
        onReply?.(t.ticket_code, { agent_name: ag, message: msg, status: "in_progress" });
        replyInput.value = "";
      };
      card.querySelector(".ho-reply-btn").addEventListener("click", sendReply);
      replyInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); sendReply(); }
      });

      list.appendChild(card);
    });
  }

  return { renderModules, renderHandovers, escapeHtml };
})();
