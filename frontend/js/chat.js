const messagesEl = document.querySelector("#messages");
const typingEl = document.querySelector("#typing");
const formEl = document.querySelector("#chatForm");
const inputEl = document.querySelector("#messageInput");
const sendBtn = document.querySelector("#sendBtn");
const clearBtn = document.querySelector("#clearBtn");
const errorEl = document.querySelector("#chatError");

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ESCAPES[char]);

function formatTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
}

function scrollToBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

export function addMessage(message) {
  const isUser = message.sender === "user";
  const createdAt = message.created_at || new Date().toISOString();
  const article = document.createElement("article");
  article.className = `message message--${isUser ? "user" : "bot"}`;
  article.innerHTML = `
    <div class="message__head">
      <span class="message__author">${isUser ? "Вы" : "Ассистент"}</span>
      <time class="message__time" datetime="${escapeHtml(createdAt)}">${escapeHtml(formatTime(createdAt))}</time>
    </div>
    <div class="message__body"><p>${escapeHtml(message.text)}</p></div>
  `;
  messagesEl.append(article);
  scrollToBottom();
}

export function clearMessages() {
  messagesEl.replaceChildren();
}

export function showHistory(messages) {
  clearMessages();
  messages.forEach(addMessage);
}

export function setTyping(visible) {
  typingEl.hidden = !visible;
  if (visible) scrollToBottom();
}

export function setBusy(busy) {
  inputEl.disabled = busy;
  sendBtn.disabled = busy;
  clearBtn.disabled = busy;
}

export function setChatError(message = "") {
  errorEl.textContent = message;
  errorEl.hidden = !message;
}

export function setDraft(text) {
  inputEl.value = text;
  setChatError("");
  inputEl.focus();
}

export function clearInput() {
  inputEl.value = "";
}

export function focusInput() {
  if (!inputEl.disabled) inputEl.focus();
}

export function resetChat() {
  clearMessages();
  setTyping(false);
  setChatError("");
  setBusy(false);
  clearInput();
}

export function initChat({ onSend, onClear }) {
  const submit = () => {
    if (inputEl.disabled) return;
    const text = inputEl.value.trim();
    if (!text) {
      setChatError("Введите сообщение");
      inputEl.focus();
      return;
    }
    setChatError("");
    onSend(text);
  };

  formEl.addEventListener("submit", (event) => {
    event.preventDefault();
    submit();
  });

  inputEl.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      submit();
    }
  });

  clearBtn.addEventListener("click", () => onClear());
}
