const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api").replace(/\/$/, "");
const TOKEN_KEY = "urja-sathi-access-token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_URL}${path}`, { ...options, headers });
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await response.json() : null;
  if (!response.ok) {
    const message = body?.detail || body?.message || `Request failed (${response.status}).`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return body;
}

export const api = {
  register: (data) =>
    request("/auth/register", { method: "POST", body: JSON.stringify(data) }),
  login: (data) =>
    request("/auth/token", { method: "POST", body: JSON.stringify(data) }),
  me: () => request("/auth/me"),
  analytics: () => request("/analytics/summary"),
  complaints: (params = "") => request(`/complaints${params}`),
  offices: () => request("/complaints/offices"),
  complaint: (id) => request(`/complaints/${id}`),
  createComplaint: (data) =>
    request("/complaints", { method: "POST", body: JSON.stringify(data) }),
  uploadAttachment: (id, file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request(`/complaints/${id}/attachments`, { method: "POST", body: formData });
  },
  assign: (id, data) =>
    request(`/complaints/${id}/assign`, { method: "POST", body: JSON.stringify(data) }),
  overrideAssessment: (id, data) =>
    request(`/complaints/${id}/override`, { method: "POST", body: JSON.stringify(data) }),
  updateStatus: (id, data) =>
    request(`/complaints/${id}/status`, { method: "POST", body: JSON.stringify(data) }),
};
