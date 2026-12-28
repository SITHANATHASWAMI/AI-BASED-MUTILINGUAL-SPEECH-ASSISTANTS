/**
 * VoxTel Global - Enhanced Voice Features
 * Task 15: Multilingual Speech Assistant
 * Real-time status dashboard, conversation export, voice history
 */

(function() {
  'use strict';

  // ========== Real-time Voice Status Dashboard ==========
  
  class VoiceStatusDashboard {
    constructor(containerId) {
      this.container = document.getElementById(containerId);
      this.metrics = {
        stt: { label: 'Speech Recognition', value: 0, unit: '%' },
        language: { label: 'Language Confidence', value: 0, unit: '%' },
        intent: { label: 'Intent Detection', value: 0, unit: '%' },
        rag: { label: 'Knowledge Match', value: 0, unit: '%' },
        handover: { label: 'Human Handover Risk', value: 0, unit: '%' },
        latency: { label: 'Response Time', value: 0, unit: 'ms' }
      };
      this.render();
    }

    update(trace) {
      if (!trace) return;
      
      // Extract metrics from pipeline trace
      this.metrics.stt.value = Math.round((trace.input?.stt_confidence || 0) * 100);
      this.metrics.language.value = Math.round((trace.language?.confidence || 0) * 100);
      this.metrics.intent.value = Math.round((trace.intent_confidence || 0) * 100);
      this.metrics.rag.value = Math.round((trace.rag?.top_score || 0) * 100);
      this.metrics.handover.value = Math.round((trace.handover?.escalation_score || 0) * 100);
      this.metrics.latency.value = trace.total_latency_ms || 0;
      
      this.render();
      this.animateMetrics();
    }

    render() {
      if (!this.container) return;
      
      this.container.innerHTML = `
        <div class="voice-status-dashboard">
          ${Object.entries(this.metrics).map(([key, metric]) => `
            <div class="status-metric" data-metric="${key}">
              <div class="metric-label">${metric.label}</div>
              <div class="metric-value">${metric.value}${metric.unit}</div>
              <div class="confidence-meter">
                <div class="confidence-bar">
                  <div class="confidence-fill" style="width: ${metric.value > 100 ? 100 : metric.value}%"></div>
                </div>
              </div>
            </div>
          `).join('')}
        </div>
      `;
    }

    animateMetrics() {
      const fills = this.container.querySelectorAll('.confidence-fill');
      fills.forEach((fill, i) => {
        fill.style.transition = 'none';
        fill.style.width = '0%';
        setTimeout(() => {
          fill.style.transition = 'width 0.6s cubic-bezier(0.4, 0, 0.2, 1)';
          const metric = Object.values(this.metrics)[i];
          fill.style.width = `${metric.value > 100 ? 100 : metric.value}%`;
        }, 50);
      });
    }

    show() {
      if (this.container) {
        this.container.style.display = 'block';
        this.container.style.animation = 'message-appear 0.3s ease-out';
      }
    }

    hide() {
      if (this.container) this.container.style.display = 'none';
    }
  }

  // ========== Typing Indicator ==========
  
  class TypingIndicator {
    constructor(messagesListId) {
      this.messagesList = document.getElementById(messagesListId);
      this.indicator = null;
    }

    show(text = 'VoxTel AI is thinking') {
      this.hide(); // Remove existing indicator
      
      this.indicator = document.createElement('div');
      this.indicator.className = 'typing-indicator';
      this.indicator.setAttribute('role', 'status');
      this.indicator.setAttribute('aria-live', 'polite');
      this.indicator.innerHTML = `
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span style="margin-left: 8px; font-size: 12px; color: #5d698c;">${text}...</span>
      `;
      
      this.messagesList.appendChild(this.indicator);
      this.messagesList.scrollTop = this.messagesList.scrollHeight;
    }

    hide() {
      if (this.indicator) {
        this.indicator.remove();
        this.indicator = null;
      }
    }
  }

  // ========== Conversation Export ==========
  
  class ConversationExporter {
    constructor() {
      this.modal = null;
      this.conversations = [];
    }

    addMessage(message) {
      this.conversations.push({
        timestamp: new Date().toISOString(),
        role: message.role || 'user',
        text: message.text || message.raw_text || '',
        language: message.language || 'en-IN',
        intent: message.intent || null,
        confidence: message.confidence || null
      });
    }

    showExportModal() {
      this.modal = document.createElement('div');
      this.modal.className = 'export-modal';
      this.modal.innerHTML = `
        <div class="export-panel" role="dialog" aria-labelledby="export-title" aria-modal="true">
          <h2 id="export-title" class="export-title">Export Conversation</h2>
          <p class="export-desc">Choose a format to download your conversation history</p>
          
          <div class="export-options">
            <div class="export-option" data-format="json" role="button" tabindex="0">
              <div class="export-icon">📄</div>
              <div class="export-option-text">
                <div class="export-option-label">JSON (Technical)</div>
                <div class="export-option-desc">Complete trace data with metadata</div>
              </div>
            </div>
            
            <div class="export-option" data-format="txt" role="button" tabindex="0">
              <div class="export-icon">📝</div>
              <div class="export-option-text">
                <div class="export-option-label">Plain Text</div>
                <div class="export-option-desc">Human-readable conversation log</div>
              </div>
            </div>
            
            <div class="export-option" data-format="csv" role="button" tabindex="0">
              <div class="export-icon">📊</div>
              <div class="export-option-text">
                <div class="export-option-label">CSV Spreadsheet</div>
                <div class="export-option-desc">Import into Excel or Google Sheets</div>
              </div>
            </div>
          </div>
          
          <div class="export-actions">
            <button class="btn-export secondary" id="cancel-export">Cancel</button>
            <button class="btn-export primary" id="download-export" disabled>Download</button>
          </div>
        </div>
      `;
      
      document.body.appendChild(this.modal);
      
      // Event listeners
      let selectedFormat = null;
      this.modal.querySelectorAll('.export-option').forEach(option => {
        option.addEventListener('click', () => {
          this.modal.querySelectorAll('.export-option').forEach(o => o.style.borderColor = '#c7d2fe');
          option.style.borderColor = '#4f46e5';
          selectedFormat = option.dataset.format;
          document.getElementById('download-export').disabled = false;
        });
      });
      
      document.getElementById('cancel-export').addEventListener('click', () => this.closeModal());
      document.getElementById('download-export').addEventListener('click', () => {
        if (selectedFormat) this.downloadConversation(selectedFormat);
      });
      
      // Close on backdrop click
      this.modal.addEventListener('click', (e) => {
        if (e.target === this.modal) this.closeModal();
      });
      
      // Escape key
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && this.modal) this.closeModal();
      });
    }

    closeModal() {
      if (this.modal) {
        this.modal.remove();
        this.modal = null;
      }
    }

    downloadConversation(format) {
      let content, filename, mimeType;
      
      const timestamp = new Date().toISOString().split('T')[0];
      
      switch(format) {
        case 'json':
          content = JSON.stringify(this.conversations, null, 2);
          filename = `voxtel_conversation_${timestamp}.json`;
          mimeType = 'application/json';
          break;
          
        case 'txt':
          content = this.conversations.map(msg => 
            `[${new Date(msg.timestamp).toLocaleString()}] ${msg.role.toUpperCase()}: ${msg.text}`
          ).join('\n\n');
          filename = `voxtel_conversation_${timestamp}.txt`;
          mimeType = 'text/plain';
          break;
          
        case 'csv':
          content = 'Timestamp,Role,Language,Intent,Confidence,Text\n' +
            this.conversations.map(msg => 
              `"${msg.timestamp}","${msg.role}","${msg.language}","${msg.intent || ''}","${msg.confidence || ''}","${msg.text.replace(/"/g, '""')}"`
            ).join('\n');
          filename = `voxtel_conversation_${timestamp}.csv`;
          mimeType = 'text/csv';
          break;
      }
      
      const blob = new Blob([content], { type: mimeType });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      
      this.closeModal();
      this.showToast(`✅ Downloaded ${filename}`);
    }

    showToast(message) {
      const toast = document.createElement('div');
      toast.className = 'toast';
      toast.textContent = message;
      toast.style.cssText = `
        position: fixed;
        bottom: 24px;
        right: 24px;
        background: linear-gradient(135deg, #4f46e5, #7c3aed);
        color: white;
        padding: 12px 20px;
        border-radius: 12px;
        box-shadow: 0 8px 24px rgba(79, 70, 229, 0.3);
        z-index: 10000;
        font-weight: 600;
        animation: message-appear 0.3s ease-out;
      `;
      document.body.appendChild(toast);
      setTimeout(() => toast.remove(), 3000);
    }
  }

  // ========== Voice History Carousel ==========
  
  class VoiceHistoryCarousel {
    constructor(containerId) {
      this.container = document.getElementById(containerId);
      this.sessions = [];
    }

    addSession(sessionData) {
      this.sessions.unshift({
        id: sessionData.session_id,
        timestamp: new Date(),
        preview: sessionData.preview || 'New conversation',
        language: sessionData.language || 'en-IN',
        turns: sessionData.turns || 1,
        intent: sessionData.intent || 'general'
      });
      
      // Keep last 10 sessions
      if (this.sessions.length > 10) this.sessions.pop();
      
      this.render();
    }

    render() {
      if (!this.container || this.sessions.length === 0) return;
      
      this.container.innerHTML = `
        <div class="history-carousel">
          <h3 style="font-size: 15px; font-weight: 700; color: #111834; margin-bottom: 12px;">
            Recent Conversations
          </h3>
          <div class="history-track">
            ${this.sessions.map(session => `
              <div class="history-card" data-session-id="${session.id}" role="button" tabindex="0">
                <div class="history-timestamp">
                  ${this.formatTime(session.timestamp)}
                </div>
                <div class="history-preview">${this.escapeHtml(session.preview)}</div>
                <div class="history-meta">
                  <span class="history-tag">${session.language}</span>
                  <span class="history-tag">${session.turns} turns</span>
                  <span class="history-tag">${session.intent}</span>
                </div>
              </div>
            `).join('')}
          </div>
        </div>
      `;
      
      // Add click handlers
      this.container.querySelectorAll('.history-card').forEach(card => {
        card.addEventListener('click', () => {
          const sessionId = card.dataset.sessionId;
          this.loadSession(sessionId);
        });
      });
    }

    formatTime(date) {
      const now = new Date();
      const diff = now - date;
      const minutes = Math.floor(diff / 60000);
      const hours = Math.floor(minutes / 60);
      const days = Math.floor(hours / 24);
      
      if (minutes < 1) return 'Just now';
      if (minutes < 60) return `${minutes}m ago`;
      if (hours < 24) return `${hours}h ago`;
      if (days < 7) return `${days}d ago`;
      return date.toLocaleDateString();
    }

    escapeHtml(text) {
      const div = document.createElement('div');
      div.textContent = text;
      return div.innerHTML;
    }

    loadSession(sessionId) {
      console.log('Loading session:', sessionId);
      // Trigger session load event
      window.dispatchEvent(new CustomEvent('voxtel:load-session', { 
        detail: { sessionId } 
      }));
    }
  }

  // ========== Quick Actions Panel ==========
  
  class QuickActionsPanel {
    constructor(containerId) {
      this.container = document.getElementById(containerId);
      this.actions = [
        {
          icon: '💳',
          label: 'Check Bill',
          desc: 'Outstanding balance',
          query: 'What is my current bill amount and due date?'
        },
        {
          icon: '📱',
          label: '5G Plans',
          desc: 'Upgrade options',
          query: 'Show me available 5G plans with unlimited data'
        },
        {
          icon: '🔧',
          label: 'Report Issue',
          desc: 'Network problem',
          query: 'I want to register a complaint about network issues'
        },
        {
          icon: '👤',
          label: 'Talk to Agent',
          desc: 'Human support',
          query: 'I need to speak with a human customer service agent'
        }
      ];
      this.render();
    }

    render() {
      if (!this.container) return;
      
      this.container.innerHTML = `
        <div class="quick-actions-grid">
          ${this.actions.map((action, i) => `
            <div class="quick-action-card" data-action-index="${i}" role="button" tabindex="0">
              <div class="quick-action-icon">${action.icon}</div>
              <div class="quick-action-label">${action.label}</div>
              <div class="quick-action-desc">${action.desc}</div>
            </div>
          `).join('')}
        </div>
      `;
      
      // Add click handlers
      this.container.querySelectorAll('.quick-action-card').forEach(card => {
        card.addEventListener('click', () => {
          const index = parseInt(card.dataset.actionIndex);
          this.triggerAction(this.actions[index]);
        });
      });
    }

    triggerAction(action) {
      window.dispatchEvent(new CustomEvent('voxtel:quick-action', {
        detail: { query: action.query, label: action.label }
      }));
    }
  }

  // ========== Export to global scope ==========
  
  window.VoxTelEnhancements = {
    VoiceStatusDashboard,
    TypingIndicator,
    ConversationExporter,
    VoiceHistoryCarousel,
    QuickActionsPanel
  };

})();
