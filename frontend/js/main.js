import { api, clearToken, getToken, setToken } from "./api.js";
import {
  addMessage,
  clearInput,
  clearMessages,
  focusInput,
  initChat,
  resetChat,
  setBusy,
  setChatError,
  setDraft,
  setTyping,
  showHistory,
} from "./chat.js";
import { ChatSocket } from "./ws.js";

const TYPING_MS = 650;
const SESSION_KEY = "coursebot.sessionId";
const WELCOME = "Здравствуйте! Задайте вопрос о курсе — подскажу, что делать.";
const CONNECT_ERROR = "Не удалось подключиться к чату. Обновите страницу.";

const authView = document.querySelector("#authView");
const chatView = document.querySelector("#chatView");
const authForm = document.querySelector("#authForm");
const authError = document.querySelector("#authError");
const emailInput = document.querySelector("#emailInput");
const passwordInput = document.querySelector("#passwordInput");
const authSubmit = document.querySelector("#authSubmit");
const userPanel = document.querySelector("#userPanel");
const userEmail = document.querySelector("#userEmail");
const logoutBtn = document.querySelector("#logoutBtn");
const tabs = document.querySelectorAll(".tab");
const prompts = document.querySelectorAll(".prompt");

let authMode = "login";
let socket = null;
let sessionId = null;
let busy = false;

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const errorText = (error) => error?.message || "Что-то пошло не так";

function storedSessionId() {
  const id = Number(localStorage.getItem(SESSION_KEY));
  return Number.isInteger(id) && id > 0 ? id : null;
}

function saveSessionId(id) {
  if (id) localStorage.setItem(SESSION_KEY, id);
  else localStorage.removeItem(SESSION_KEY);
}

function showAuthError(message = "") {
  authError.textContent = message;
  authError.hidden = !message;
}

function setAuthMode(mode) {
  authMode = mode;
  tabs.forEach((tab) => {
    const active = tab.dataset.mode === mode;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  passwordInput.autocomplete = mode === "register" ? "new-password" : "current-password";
  authSubmit.textContent = mode === "register" ? "Создать аккаунт" : "Войти";
  showAuthError();
}

function showView(name) {
  const chat = name === "chat";
  authView.hidden = chat;
  chatView.hidden = !chat;
  userPanel.hidden = !chat;
}

function closeSocket() {
  socket?.close();
  socket = null;
}

function resetToAuth(message = "") {
  closeSocket();
  clearToken();
  saveSessionId(null);
  sessionId = null;
  busy = false;
  resetChat();
  authForm.reset();
  showView("auth");
  setAuthMode("login");
  showAuthError(message);
  emailInput.focus();
}

function addWelcome() {
  addMessage({ sender: "bot", text: WELCOME, created_at: new Date().toISOString() });
}

async function startSession() {
  const session = await api.createSession();
  sessionId = session.id;
  saveSessionId(session.id);
  clearMessages();
  addWelcome();
}

async function restoreSession() {
  const stored = storedSessionId();
  if (!stored) {
    await startSession();
    return;
  }

  try {
    const history = await api.history(stored);
    sessionId = stored;
    showHistory(history.messages);
    if (!history.messages.length) addWelcome();
  } catch (error) {
    if (![403, 404].includes(error.status)) throw error;
    saveSessionId(null);
    await startSession();
  }
}

async function connectSocket() {
  closeSocket();

  const token = getToken();
  const current = sessionId;
  if (!token || !current) throw new Error(CONNECT_ERROR);

  const next = new ChatSocket();
  const connected = await next
    .connect(current, token)
    .then(() => true)
    .catch(() => false);

  if (connected && sessionId === current && getToken() === token) {
    socket = next;
    return;
  }
  next.close();
  throw new Error(CONNECT_ERROR);
}

async function openChat() {
  const user = await api.me();
  userEmail.textContent = user.email;
  showView("chat");

  try {
    await restoreSession();
    await connectSocket();
  } catch (error) {
    setChatError(errorText(error));
  }
  focusInput();
}

async function handleAuthSubmit(event) {
  event.preventDefault();
  showAuthError();
  authSubmit.disabled = true;

  const email = emailInput.value.trim();
  const password = passwordInput.value;

  try {
    if (authMode === "register") await api.register(email, password);
    const data = await api.login(email, password);
    setToken(data.access_token);
    authForm.reset();
    await openChat();
  } catch (error) {
    showAuthError(errorText(error));
  } finally {
    authSubmit.disabled = false;
  }
}

async function handleSend(text) {
  if (busy || !sessionId) return;

  if (!socket?.isOpen) {
    setChatError("Нет соединения с чатом. Обновите страницу.");
    return;
  }

  const current = sessionId;
  busy = true;
  setChatError("");
  setBusy(true);
  setTyping(true);
  addMessage({ sender: "user", text, created_at: new Date().toISOString() });
  clearInput();

  try {
    const [response] = await Promise.all([socket.sendAndWait(text), delay(TYPING_MS)]);
    if (sessionId === current) {
      setTyping(false);
      addMessage(response.bot_message);
    }
  } catch (error) {
    if (sessionId === current) setChatError(errorText(error));
  } finally {
    if (sessionId === current) {
      setTyping(false);
      setBusy(false);
      busy = false;
      focusInput();
    }
  }
}

async function handleClear() {
  if (busy || !sessionId) return;
  if (!window.confirm("Начать новый диалог?")) return;

  busy = true;
  setBusy(true);
  setChatError("");

  try {
    closeSocket();
    await startSession();
    await connectSocket();
  } catch (error) {
    setChatError(errorText(error));
  } finally {
    busy = false;
    setBusy(false);
    focusInput();
  }
}

function bindEvents() {
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => setAuthMode(tab.dataset.mode));
  });

  authForm.addEventListener("submit", handleAuthSubmit);
  emailInput.addEventListener("input", () => showAuthError());
  passwordInput.addEventListener("input", () => showAuthError());
  logoutBtn.addEventListener("click", () => resetToAuth());

  prompts.forEach((button) => {
    button.addEventListener("click", () => {
      if (!busy) setDraft(button.dataset.prompt || "");
    });
  });
}

function init() {
  initChat({ onSend: handleSend, onClear: handleClear });
  bindEvents();
  setAuthMode("login");

  if (!getToken()) {
    emailInput.focus();
    return;
  }

  openChat().catch((error) => {
    if (error.status !== 401) resetToAuth(errorText(error));
  });
}

init();
