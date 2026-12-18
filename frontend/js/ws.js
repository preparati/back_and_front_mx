import { wsUrl } from "./config.js";

const CONNECT_TIMEOUT = 8000;
const RESPONSE_TIMEOUT = 15000;

export class ChatSocket {
  socket = null;
  pending = null;

  get isOpen() {
    return this.socket?.readyState === WebSocket.OPEN;
  }

  connect(sessionId, token) {
    this.close();

    return new Promise((resolve, reject) => {
      const socket = new WebSocket(wsUrl(sessionId));
      this.socket = socket;
      let authed = false;

      const timer = setTimeout(() => {
        if (authed) return;
        authed = true;
        reject(new Error("Сервер не ответил"));
        socket.close();
      }, CONNECT_TIMEOUT);

      const failAuth = (message) => {
        if (authed) return;
        authed = true;
        clearTimeout(timer);
        reject(new Error(message));
      };

      socket.onopen = () => socket.send(JSON.stringify({ type: "auth", token }));

      socket.onmessage = (event) => {
        let frame;
        try {
          frame = JSON.parse(event.data);
        } catch {
          return;
        }

        if (!authed) {
          if (frame.type === "auth_ok") {
            authed = true;
            clearTimeout(timer);
            resolve();
          } else if (frame.type === "auth_error") {
            failAuth(frame.detail || "Ошибка авторизации");
          }
          return;
        }

        if (frame.type === "message") this.finish(null, frame);
        else if (frame.type === "error") this.finish(new Error(frame.detail || "Ошибка сообщения"));
      };

      socket.onclose = () => {
        clearTimeout(timer);
        if (this.socket === socket) this.socket = null;
        if (!authed) {
          failAuth("Соединение закрыто");
          return;
        }
        this.finish(new Error("Соединение потеряно"));
      };
    });
  }

  sendAndWait(text) {
    if (!this.isOpen) return Promise.reject(new Error("Нет соединения с чатом"));

    this.finish(new Error("Запрос отменён"));

    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending = null;
        reject(new Error("Бот не ответил вовремя"));
      }, RESPONSE_TIMEOUT);

      this.pending = { resolve, reject, timer };
      this.socket.send(JSON.stringify({ type: "message", text }));
    });
  }

  close() {
    const socket = this.socket;
    this.socket = null;
    this.finish(new Error("Соединение закрыто"));
    if (socket && socket.readyState <= WebSocket.OPEN) socket.close();
  }

  finish(error, frame) {
    if (!this.pending) return;
    const { resolve, reject, timer } = this.pending;
    this.pending = null;
    clearTimeout(timer);
    if (error) reject(error);
    else resolve(frame);
  }
}
