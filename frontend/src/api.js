// All calls to the backend go through here.
// VITE_API_URL is set in frontend/.env (local) or in Vercel's settings (production).
const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

// localStorage can throw in some browsers (private mode), so we wrap it.
export const storage = {
  get(key) {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  },
  set(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* ignore */ }
  },
  remove(key) {
    try { localStorage.removeItem(key); } catch { /* ignore */ }
  },
};

async function request(path, { method = "GET", body, form, file, auth = true } = {}) {
  const headers = {};
  const session = storage.get("session");
  if (auth && session?.token) headers.Authorization = `Bearer ${session.token}`;

  let payload;
  if (file) {
    payload = new FormData();
    payload.append("file", file);
  } else if (form) {
    payload = new URLSearchParams(form);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(`${API_URL}${path}`, { method, headers, body: payload });
  } catch {
    throw new Error("Can't reach the server. Is the backend running? (Free servers can take ~1 min to wake up.)");
  }
  if (res.status === 401 && auth) {
    storage.remove("session");
    window.dispatchEvent(new Event("session-expired"));
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    const msg = Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail;
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  register: (data) => request("/auth/register", { method: "POST", body: data, auth: false }),
  login: (email, password) => request("/auth/login", { method: "POST", form: { username: email, password }, auth: false }),

  getProfile: () => request("/profile"),
  uploadResume: (file) => request("/profile/resume", { method: "POST", file }),
  updateProfile: (data) => request("/profile", { method: "PUT", body: data }),

  recommendations: (hideScams) => request(`/recommendations?limit=30&hide_scams=${hideScams}`),
  skillGap: () => request("/recommendations/skill-gap"),
  explain: (jobId) => request(`/recommendations/${jobId}/explain`),
  feedback: (jobId, action) => request("/recommendations/feedback", { method: "POST", body: { job_id: jobId, action } }),

  searchJobs: (params) => request(`/jobs?${new URLSearchParams(params)}`, { auth: false }),
  getJob: (id) => request(`/jobs/${id}`, { auth: false }),
  myJobs: () => request("/jobs/mine"),
  checkJob: (data) => request("/jobs/check", { method: "POST", body: data }),
  createJob: (data) => request("/jobs", { method: "POST", body: data }),
  deleteJob: (id) => request(`/jobs/${id}`, { method: "DELETE" }),
  shortlist: (id) => request(`/jobs/${id}/shortlist`),

  // Career Copilot (RAG)
  copilotStatus: () => request("/copilot/status", { auth: false }),
  copilotAsk: (question, jobId, history) =>
    request("/copilot/ask", { method: "POST", body: { question, job_id: jobId || null, history } }),
  interview: (jobId) => request(`/copilot/interview/${jobId}`),
  interviewFeedback: (jobId, question, answer) =>
    request(`/copilot/interview/${jobId}/feedback`, { method: "POST", body: { question, answer } }),
  learningPlan: (skills) => request(`/copilot/learning-plan${skills ? `?skills=${encodeURIComponent(skills)}` : ""}`),
  learnAsk: (skill, question) => request("/copilot/learn/ask", { method: "POST", body: { skill, question } }),
};
