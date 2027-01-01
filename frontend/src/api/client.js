import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "";

const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { "Content-Type": "application/json" },
});

// Attach JWT token from localStorage
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle 401 — clear token
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
    }
    return Promise.reject(err);
  }
);

// --- Auth ---
export const register = (data) => api.post("/auth/register", data);
export const login = (data) => api.post("/auth/login", data);
export const getMe = () => api.get("/auth/me");

// --- Scrape ---
export const startScrape = (data) => api.post("/scrape", data);
export const getJobs = (params) => api.get("/jobs", { params });
export const getJob = (id) => api.get(`/jobs/${id}`);
export const getJobResult = (id) => api.get(`/jobs/${id}/result`);
export const deleteJob = (id) => api.delete(`/jobs/${id}`);
export const getPageContent = (jobId, idx = 0) =>
  api.get(`/jobs/${jobId}/pages/${idx}/content`);

// --- Batch ---
export const startBatch = (data) => api.post("/batch", data);

// --- Search ---
export const searchPages = (data) => api.post("/search", data);

// --- Diff ---
export const diffJobs = (a, b) => api.get(`/diff/${a}/${b}`);

// --- Export ---
export const exportResult = (data) =>
  api.post("/export", data, { responseType: "blob" });

// --- Schedules ---
export const createSchedule = (data) => api.post("/schedules", data);
export const getSchedules = () => api.get("/schedules");
export const deleteSchedule = (id) => api.delete(`/schedules/${id}`);

// --- Re-analyze ---
export const reanalyze = (jobId, customPrompt) =>
  api.post(`/jobs/${jobId}/reanalyze`, null, {
    params: customPrompt ? { custom_prompt: customPrompt } : {},
  });

// --- WebSocket ---
export const connectWebSocket = (jobId) => {
  const wsBase = API_BASE.replace(/^http/, "ws") || `ws://${window.location.host}`;
  return new WebSocket(`${wsBase}/api/v1/ws/${jobId}`);
};

export default api;
