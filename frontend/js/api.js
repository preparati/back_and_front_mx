import { API_BASE } from "./config.js";

const TOKEN_KEY = "coursebot.token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (token) => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

function errorMessage(data, status) {
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail)) {
    return data.detail.map((item) => item.msg).filter(Boolean).join("; ");
  }
  return [502, 503, 504].includes(status)
    ? "Сервер временно недоступен"
    : `Ошибка запроса (${status})`;
}

async function request(path, method = "GET", body, auth = true) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (auth) {
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Нет связи с сервером");
  }

  const data = await response.json().catch(() => null);
  if (response.ok) return data;

  if (response.status === 401 && auth) {
    clearToken();
    window.location.reload();
  }
  const error = new Error(errorMessage(data, response.status));
  error.status = response.status;
  throw error;
}

export const api = {
  register: (email, password) => request("/auth/register", "POST", { email, password }, false),
  login: (email, password) => request("/auth/login", "POST", { email, password }, false),
  me: () => request("/auth/me"),
  createSession: () => request("/chat/session", "POST"),
  history: (sessionId) => request(`/chat/history/${sessionId}`),
};
