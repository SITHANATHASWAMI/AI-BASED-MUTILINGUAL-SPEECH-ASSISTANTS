/* API Client for VoxTel Global FastAPI backend */
window.VoxTelAPI = {
  tokenKey: "voxtel_auth_token",
  getToken() { return localStorage.getItem(this.tokenKey) || ""; },
  setToken(tok) { tok ? localStorage.setItem(this.tokenKey, tok) : localStorage.removeItem(this.tokenKey); },

  async request(path, options = {}) {
    const token = this.getToken();
    const headers = options.body instanceof FormData ? {} : { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(path, { ...options, headers: { ...headers, ...(options.headers || {}) } });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const err = await res.json();
        detail = err.detail || err.message || detail;
      } catch (_) {}
      throw new Error(detail);
    }
    return res.json();
  },
  getHealth() { return this.request("/api/health"); },
  initDb() { return this.request("/api/db/init", { method: "POST" }); },

  // Auth + Google OAuth
  signup(payload) { return this.request("/api/auth/signup", { method: "POST", body: JSON.stringify(payload) }); },
  login(payload) { return this.request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }); },
  demoLogin() { return this.request("/api/auth/demo", { method: "POST" }); },
  me() { return this.request("/api/auth/me"); },
  logout() { return this.request("/api/auth/logout", { method: "POST" }); },
  getGoogleUrl() { return this.request("/api/auth/google/url"); },

  // 7,923+ World Languages
  searchLanguages(q = "", tier = 0, limit = 60) {
    return this.request(`/api/languages/catalog?q=${encodeURIComponent(q)}&tier=${tier}&limit=${limit}`);
  },
  getLanguageStats() { return this.request("/api/languages/stats"); },

  // Emergency SOS Hub
  getEmergencyDirectory() { return this.request("/api/emergency/directory"); },
  triggerSOS(payload) { return this.request("/api/emergency/sos", { method: "POST", body: JSON.stringify(payload) }); },
  speakEmergency(payload) { return this.request("/api/emergency/speak", { method: "POST", body: JSON.stringify(payload) }); },

  // Core Telecom & Modules
  getCustomers() { return this.request("/api/customers"); },
  getCustomerOverview(id) { return this.request(`/api/customers/${id}/overview`); },
  getPackages(category = "") {
    const q = category ? `?category=${encodeURIComponent(category)}` : "";
    return this.request(`/api/packages${q}`);
  },
  createComplaint(payload) { return this.request("/api/complaints", { method: "POST", body: JSON.stringify(payload) }); },
  sendChat(payload) { return this.request("/api/chat", { method: "POST", body: JSON.stringify(payload) }); },
  getSessionTurns(sessionId) { return this.request(`/api/sessions/${encodeURIComponent(sessionId)}/turns`); },
  uploadAudio(formData) { return this.request("/api/voice/upload", { method: "POST", body: formData }); },
  getHandovers() { return this.request("/api/handovers"); },
  requestHandover(payload) { return this.request("/api/handovers/request", { method: "POST", body: JSON.stringify(payload) }); },
  replyHandover(ticketCode, payload) {
    return this.request(`/api/handovers/${encodeURIComponent(ticketCode)}/reply`, { method: "POST", body: JSON.stringify(payload) });
  },
  getAgentStatus() { return this.request("/api/handovers/agent-status"); },
  setAgentStatus(payload) { return this.request("/api/handovers/agent-status", { method: "POST", body: JSON.stringify(payload) }); },
  updateHandover(ticketCode, payload) {
    return this.request(`/api/handovers/${encodeURIComponent(ticketCode)}`, { method: "PATCH", body: JSON.stringify(payload) });
  },
  getModuleOutputs() { return this.request("/api/modules/outputs"); },
  readModuleFile(moduleName, relPath) {
    return this.request(`/api/modules/outputs/${encodeURIComponent(moduleName)}/file?path=${encodeURIComponent(relPath)}`);
  },
  retrainModules() { return this.request("/api/modules/retrain", { method: "POST" }); },
};
