const host = window.location.hostname || "localhost";
const dev = window.location.port === "5500";

export const API_BASE = dev ? `http://${host}:8000` : "/api";

export function wsUrl(sessionId) {
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const target = dev ? `${host}:8000` : window.location.host;
  return `${protocol}://${target}/ws/chat?session_id=${encodeURIComponent(sessionId)}`;
}
