async function request(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed: ${res.status}`);
  }
  return data;
}

export const api = {
  sendMessage: (payload) =>
    request("/api/channel/message", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    }),

  sendAudioNote: (formData) =>
    request("/api/channel/audio", {
      method: "POST",
      body: formData
    }),

  synthesizeTTS: (text, lang) =>
    request("/api/channel/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang })
    }),

  getFarmerByPhone: (phone) => request(`/api/farmers/by-phone/${encodeURIComponent(phone)}`),

  registerFarmer: (payload) =>
    request("/api/farmers/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    }),

  loginFarmer: (phone, language) =>
    request("/api/farmers/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone, language })
    }),

  updateApplication: (farmerId, schemeId, status) =>
    request(`/api/farmers/${farmerId}/applications/${schemeId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status })
    }),

  startCall: (direction, phone, lang) =>
    request(`/api/call/${direction}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone, lang })
    }),

  stepCall: (sessionId, input) =>
    request(`/api/call/${sessionId}/turn`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input })
    }),

  getWeather: (taluk, lang) => request(`/api/extras/weather?taluk=${encodeURIComponent(taluk)}&lang=${lang}`),
  getPrices: (crop = "") => request(`/api/extras/prices?crop=${encodeURIComponent(crop)}`),
  getHarvest: (crop, lang) => request(`/api/extras/harvest?crop=${encodeURIComponent(crop)}&lang=${lang}`),
  getOutlets: (taluk) => request(`/api/extras/outlets?taluk=${encodeURIComponent(taluk)}`),

  officerLogin: (username, password) =>
    request("/api/officer/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password })
    }),

  getCoverage: (taluk = "", scheme = "") =>
    request(`/api/officer/coverage?taluk=${encodeURIComponent(taluk)}&scheme=${encodeURIComponent(scheme)}`),

  getContent: () => request("/api/officer/content"),

  createContent: (scheme_id, lang, type) =>
    request("/api/officer/content", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scheme_id, lang, type })
    }),

  approveContent: (id, approved, edited_draft) =>
    request(`/api/officer/content/${id}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved, officer_name: "officer", edited_draft })
    }),

  generateVideo: (id) =>
    request(`/api/officer/content/${id}/video`, {
      method: "POST"
    }),

  triggerBroadcast: (scheme_id) =>
    request("/api/officer/broadcast", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scheme_id, ignore_quiet_hours: true })
    }),

  advanceBroadcast: () =>
    request("/api/officer/broadcast/advance?force=true", {
      method: "POST"
    }),

  getJobs: () => request("/api/officer/jobs"),
  getCases: () => request("/api/officer/cases"),

  replyCase: (id, reply, close_case = true) =>
    request(`/api/officer/cases/${id}/reply`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reply, close_case, officer_name: "officer" })
    }),

  getSchemes: () => request("/api/schemes"),

  updateScheme: (id, yaml_content) =>
    request(`/api/schemes/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ yaml_content })
    }),

  getAudit: () => request("/api/officer/audit"),
  getLlmStatus: () => request("/api/llm/status"),
  trainLlm: (sample) =>
    request("/api/llm/train", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: sample ? JSON.stringify(sample) : undefined
    })
};
