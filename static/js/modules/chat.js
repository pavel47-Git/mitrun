/**
 * Messagerie (cahier des charges 8.2) :
 * - rafraîchissement toutes les 2,5 s, suspendu quand l'onglet est caché ;
 * - séparateurs de jours, accusés de lecture ✓✓ (discussions privées) ;
 * - pièces jointes (photo 5 Mo, vidéo 30 Mo, PDF 10 Mo), messages vocaux (2 min) ;
 * - réponse à un message précis (citation cliquable qui fait défiler jusqu'à l'original) ;
 * - modification pendant 1 minute par l'auteur, mention « modifié » chez tous.
 */

import { csrfToken, fetchJSON, request } from "./http.js";
import { toast } from "./toast.js";

const POLL_MS = 2500;
const LIST_EVERY = 4;
const LIMITS = { image: 5, video: 30, application: 10 };

const chat = {
  thread: null,
  scroller: null,
  form: null,
  text: null,
  lastId: 0,
  cursor: "",
  readUpto: "",
  direct: false,
  editSeconds: 60,
  voiceMax: 120,
  timer: 0,
  polls: 0,
  sending: false,
  editing: null,
  file: null,
  recorder: null,
  chunks: [],
  recordStart: 0,
  recordTimer: 0,
  recordCancelled: false,
  stream: null,
};

function nearBottom() {
  const s = chat.scroller;
  return s.scrollHeight - s.scrollTop - s.clientHeight < 140;
}

function scrollToBottom(smooth = false) {
  chat.scroller.scrollTo({ top: chat.scroller.scrollHeight, behavior: smooth ? "smooth" : "auto" });
}

function lastMessage() {
  const all = chat.thread.querySelectorAll("[data-message]");
  return all[all.length - 1] || null;
}

function toElement(html) {
  const holder = document.createElement("div");
  holder.innerHTML = html.trim();
  return holder.firstElementChild;
}

function appendMessage(payload) {
  if (document.getElementById(`m-${payload.id}`)) return false;
  chat.thread.querySelector("[data-chat-empty]")?.remove();
  const previous = lastMessage();
  if (!previous || previous.dataset.day !== payload.day) {
    const separator = document.createElement("div");
    separator.className = "chat-day";
    separator.dataset.daySeparator = payload.day;
    const label = document.createElement("span");
    label.textContent = payload.day_label;
    separator.append(label);
    chat.thread.append(separator);
  }
  const element = toElement(payload.html);
  element.classList.add("is-new");
  chat.thread.append(element);
  chat.lastId = Math.max(chat.lastId, payload.id);
  refreshEditButtons();
  return true;
}

function replaceMessage(id, html) {
  const current = document.getElementById(`m-${id}`);
  if (!current) return;
  current.replaceWith(toElement(html));
  refreshEditButtons();
}

function applyReadReceipts() {
  if (!chat.direct || !chat.readUpto) return;
  const upto = new Date(chat.readUpto).getTime();
  chat.thread.querySelectorAll(".msg--mine [data-ticks]:not(.is-read)").forEach((ticks) => {
    const created = new Date(ticks.closest("[data-message]").dataset.created).getTime();
    if (created <= upto) {
      ticks.classList.add("is-read");
      ticks.textContent = "✓✓";
      ticks.setAttribute("aria-label", "Lu");
    }
  });
}

function setBadge(count) {
  document.querySelectorAll("[data-messages-badge]").forEach((badge) => {
    badge.textContent = String(count);
    badge.hidden = count <= 0;
  });
}

async function refreshList() {
  const list = document.querySelector("[data-conversation-list]");
  const filter = document.querySelector("[data-chat-filter]");
  if (!list || (filter && filter.value.trim())) return;
  try {
    const response = await request(list.dataset.listUrl);
    if (response.ok) list.innerHTML = await response.text();
  } catch {
    /* la liste sera rafraîchie au prochain passage */
  }
}

async function poll() {
  window.clearTimeout(chat.timer);
  if (document.hidden) return;
  const params = new URLSearchParams({ apres: String(chat.lastId), depuis: chat.cursor, vu: document.hasFocus() ? "1" : "0" });
  try {
    const { ok, data } = await fetchJSON(`${chat.thread.dataset.pollUrl}?${params}`);
    if (ok && data) {
      const stick = nearBottom();
      let added = false;
      data.messages.forEach((payload) => {
        added = appendMessage(payload) || added;
      });
      data.edited.forEach((item) => replaceMessage(item.id, item.html));
      chat.cursor = data.cursor;
      if (data.read_upto) chat.readUpto = data.read_upto;
      applyReadReceipts();
      setBadge(data.unread);
      if (added && stick) scrollToBottom(true);
    }
  } catch {
    /* réseau momentanément indisponible : on réessaie au prochain tour */
  }
  chat.polls += 1;
  if (chat.polls % LIST_EVERY === 0) refreshList();
  chat.timer = window.setTimeout(poll, POLL_MS);
}

// --- Composeur -----------------------------------------------------------------------------

function updateEmptyState() {
  const empty = !chat.text.value.trim() && !chat.file;
  chat.form.classList.toggle("is-empty", empty && !chat.editing);
}

function autogrow() {
  chat.text.style.height = "auto";
  chat.text.style.height = `${Math.min(chat.text.scrollHeight, 160)}px`;
}

function showContext(name, visible) {
  chat.form.querySelector(`[data-chat-${name}]`).hidden = !visible;
}

function clearReply() {
  chat.form.querySelector("[data-reply-input]").value = "";
  showContext("reply", false);
}

function clearAttachment() {
  chat.file = null;
  chat.form.querySelector("[data-chat-file]").value = "";
  showContext("attachment", false);
  updateEmptyState();
}

function clearEditing() {
  chat.editing = null;
  showContext("editing", false);
  chat.text.value = "";
  autogrow();
  updateEmptyState();
}

function startReply(message) {
  if (chat.editing) clearEditing();
  chat.form.querySelector("[data-reply-input]").value = message.dataset.message;
  chat.form.querySelector("[data-reply-name]").textContent = message.classList.contains("msg--mine") ? "Toi" : message.dataset.authorName;
  chat.form.querySelector("[data-reply-text]").textContent = message.dataset.preview;
  showContext("reply", true);
  chat.text.focus();
}

function canEdit(message) {
  return message.hasAttribute("data-editable") && Date.now() / 1000 - Number(message.dataset.createdTs) <= chat.editSeconds;
}

function refreshEditButtons() {
  chat.thread.querySelectorAll("[data-msg-edit]").forEach((button) => {
    button.hidden = !canEdit(button.closest("[data-message]"));
  });
}

function startEdit(message) {
  if (!canEdit(message)) {
    toast("Un message ne se modifie que pendant 1 minute après l'envoi.", "info");
    refreshEditButtons();
    return;
  }
  clearReply();
  clearAttachment();
  chat.editing = message;
  chat.text.value = message.dataset.text;
  showContext("editing", true);
  autogrow();
  updateEmptyState();
  chat.text.focus();
}

function chooseFile(file) {
  if (!file) return;
  const family = file.type.split("/")[0];
  const limit = LIMITS[family === "application" ? "application" : family];
  if (!limit || (family === "application" && file.type !== "application/pdf")) {
    toast("Envoie une photo, une vidéo ou un PDF.", "error");
    clearAttachment();
    return;
  }
  if (file.size > limit * 1024 * 1024) {
    toast(`Fichier trop lourd : ${limit} Mo maximum.`, "error");
    clearAttachment();
    return;
  }
  chat.file = file;
  chat.form.querySelector("[data-attachment-name]").textContent = file.name;
  chat.form.querySelector("[data-attachment-size]").textContent = `${(file.size / 1024 / 1024).toFixed(1).replace(".", ",")} Mo`;
  showContext("attachment", true);
  updateEmptyState();
}

async function submit(extra = null) {
  if (chat.sending) return;
  if (chat.editing) {
    await submitEdit();
    return;
  }
  const body = new FormData(chat.form);
  if (extra) Object.entries(extra).forEach(([key, value]) => body.set(key, value));
  if (!extra && !chat.text.value.trim() && !chat.file) return;
  chat.sending = true;
  chat.form.querySelectorAll("button").forEach((button) => (button.disabled = true));
  try {
    const { ok, data } = await fetchJSON(chat.form.action, { method: "POST", body });
    if (!ok || !data) {
      toast((data && data.error) || "Message non envoyé. Réessaie.", "error");
      return;
    }
    appendMessage(data.message);
    scrollToBottom(true);
    if (!extra) {
      chat.text.value = "";
      autogrow();
    }
    clearReply();
    clearAttachment();
    refreshList();
  } catch {
    toast("Connexion impossible. Vérifie ton réseau.", "error");
  } finally {
    chat.sending = false;
    chat.form.querySelectorAll("button").forEach((button) => (button.disabled = false));
    updateEmptyState();
  }
}

async function submitEdit() {
  const message = chat.editing;
  const text = chat.text.value.trim();
  if (!text) return;
  const body = new FormData();
  body.append("csrfmiddlewaretoken", csrfToken());
  body.append("text", text);
  chat.sending = true;
  try {
    const { ok, data } = await fetchJSON(message.dataset.editUrl, { method: "POST", body });
    if (!ok || !data) {
      toast((data && data.error) || "Modification impossible.", "error");
      return;
    }
    replaceMessage(data.id, data.html);
    clearEditing();
  } catch {
    toast("Connexion impossible. Vérifie ton réseau.", "error");
  } finally {
    chat.sending = false;
  }
}

// --- Messages vocaux -------------------------------------------------------------------------

function formatClock(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function showRecorder(visible) {
  chat.form.querySelector("[data-composer-row]").hidden = visible;
  chat.form.querySelector("[data-chat-recorder]").hidden = !visible;
}

function stopStream() {
  chat.stream?.getTracks().forEach((track) => track.stop());
  chat.stream = null;
}

async function startRecording() {
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    toast("Le micro n'est disponible qu'en HTTPS (ou sur localhost) dans un navigateur récent.", "error");
    return;
  }
  try {
    chat.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch {
    toast("Accès au micro refusé. Autorise-le dans ton navigateur pour envoyer un vocal.", "error");
    return;
  }
  const types = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
  const mimeType = types.find((type) => MediaRecorder.isTypeSupported(type)) || "";
  chat.recorder = new MediaRecorder(chat.stream, mimeType ? { mimeType } : undefined);
  chat.chunks = [];
  chat.recordCancelled = false;
  chat.recorder.addEventListener("dataavailable", (event) => {
    if (event.data.size) chat.chunks.push(event.data);
  });
  chat.recorder.addEventListener("stop", onRecordingStopped);
  chat.recorder.start(250);
  chat.recordStart = performance.now();
  const time = chat.form.querySelector("[data-rec-time]");
  time.textContent = "0:00";
  chat.recordTimer = window.setInterval(() => {
    const elapsed = (performance.now() - chat.recordStart) / 1000;
    time.textContent = formatClock(elapsed);
    if (elapsed >= chat.voiceMax) {
      toast("2 minutes maximum : le vocal est envoyé.", "info");
      stopRecording(false);
    }
  }, 250);
  showRecorder(true);
}

function stopRecording(cancel) {
  window.clearInterval(chat.recordTimer);
  chat.recordCancelled = cancel;
  if (chat.recorder && chat.recorder.state !== "inactive") chat.recorder.stop();
  showRecorder(false);
}

function onRecordingStopped() {
  stopStream();
  const duration = Math.min(chat.voiceMax, Math.round((performance.now() - chat.recordStart) / 1000));
  if (chat.recordCancelled || !chat.chunks.length) return;
  if (duration < 1) {
    toast("Vocal trop court.", "info");
    return;
  }
  const type = chat.recorder.mimeType || "audio/webm";
  const extension = type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : "webm";
  const blob = new Blob(chat.chunks, { type });
  const file = new File([blob], `vocal.${extension}`, { type });
  submit({ voice: file, duration: String(duration), text: "" });
}

function setupVoicePlayers() {
  document.addEventListener("click", (event) => {
    const play = event.target.closest("[data-voice-play]");
    const track = event.target.closest("[data-voice-track]");
    const player = (play || track)?.closest("[data-voice]");
    if (!player) return;
    const audio = player.querySelector("[data-voice-audio]");
    if (track && audio.duration) {
      const rect = track.getBoundingClientRect();
      audio.currentTime = ((event.clientX - rect.left) / rect.width) * audio.duration;
      return;
    }
    document.querySelectorAll("[data-voice-audio]").forEach((other) => {
      if (other !== audio) other.pause();
    });
    if (audio.paused) audio.play().catch(() => toast("Lecture impossible.", "error"));
    else audio.pause();
  });

  document.addEventListener(
    "play",
    (event) => {
      const player = event.target.closest?.("[data-voice]");
      if (player) player.querySelector("[data-voice-play]").innerHTML = pauseIcon;
    },
    true,
  );
  document.addEventListener(
    "pause",
    (event) => {
      const player = event.target.closest?.("[data-voice]");
      if (player) player.querySelector("[data-voice-play]").innerHTML = playIcon;
    },
    true,
  );
  document.addEventListener(
    "timeupdate",
    (event) => {
      const player = event.target.closest?.("[data-voice]");
      if (!player) return;
      const audio = event.target;
      const total = Number.isFinite(audio.duration) ? audio.duration : 0;
      player.querySelector("[data-voice-bar]").style.transform = `scaleX(${total ? audio.currentTime / total : 0})`;
      player.querySelector("[data-voice-time]").textContent = formatClock(audio.currentTime);
    },
    true,
  );
  document.addEventListener(
    "ended",
    (event) => {
      const player = event.target.closest?.("[data-voice]");
      if (player) player.querySelector("[data-voice-bar]").style.transform = "scaleX(0)";
    },
    true,
  );
}

const svg = (paths) =>
  `<svg class="icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
const playIcon = svg('<path d="M7 4.5v15l12-7.5z"/>');
const pauseIcon = svg('<rect x="6" y="4.5" width="4" height="15" rx="1"/><rect x="14" y="4.5" width="4" height="15" rx="1"/>');

// --- Liste des discussions -------------------------------------------------------------------

function setupFilter() {
  const filter = document.querySelector("[data-chat-filter]");
  const results = document.querySelector("[data-member-results]");
  if (!filter) return;
  let timer = 0;
  filter.addEventListener("input", () => {
    const needle = filter.value.trim().toLowerCase();
    document.querySelectorAll("[data-conversation-list] [data-chat-item]").forEach((item) => {
      item.closest("li").hidden = Boolean(needle) && !item.dataset.search.includes(needle);
    });
    window.clearTimeout(timer);
    if (needle.length < 2) {
      results.innerHTML = "";
      return;
    }
    timer = window.setTimeout(async () => {
      try {
        const response = await request(`${filter.dataset.memberUrl}?${new URLSearchParams({ q: filter.value.trim() })}`);
        if (response.ok) results.innerHTML = await response.text();
      } catch {
        results.innerHTML = "";
      }
    }, 250);
  });
}

// --- Messages précédents et citations ---------------------------------------------------------

async function loadOlder(button) {
  button.disabled = true;
  const previousHeight = chat.scroller.scrollHeight;
  try {
    const response = await request(button.dataset.chatOlder);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const holder = document.createElement("div");
    holder.innerHTML = await response.text();
    const container = button.closest(".chat-older");
    const firstSeparator = chat.thread.querySelector("[data-day-separator]");
    const fragmentSeparators = holder.querySelectorAll("[data-day-separator]");
    const lastInserted = fragmentSeparators[fragmentSeparators.length - 1];
    container.replaceWith(...holder.childNodes);
    // Même jour de part et d'autre de la jonction : un seul séparateur.
    if (firstSeparator && lastInserted && firstSeparator.dataset.daySeparator === lastInserted.dataset.daySeparator) {
      firstSeparator.remove();
    }
    chat.scroller.scrollTop += chat.scroller.scrollHeight - previousHeight;
    refreshEditButtons();
  } catch {
    button.disabled = false;
    toast("Impossible de charger les messages précédents.", "error");
  }
}

function jumpTo(id) {
  const target = document.getElementById(id);
  if (!target) {
    toast("Ce message est plus ancien : charge les messages précédents.", "info");
    return;
  }
  target.scrollIntoView({ block: "center", behavior: "smooth" });
  target.classList.remove("is-flash");
  void target.offsetWidth;
  target.classList.add("is-flash");
}

export function initChat() {
  setupFilter();
  chat.thread = document.querySelector("[data-chat-thread]");
  if (!chat.thread) return;
  setupVoicePlayers();
  chat.scroller = document.querySelector("[data-chat-scroll]");
  chat.form = document.querySelector("form[data-chat-form]");
  chat.text = chat.form.querySelector("[data-chat-text]");
  chat.lastId = Number(chat.thread.dataset.lastId) || 0;
  chat.cursor = chat.thread.dataset.cursor;
  chat.readUpto = chat.thread.dataset.readUpto;
  chat.direct = chat.thread.dataset.direct === "1";
  chat.editSeconds = Number(chat.thread.dataset.editSeconds) || 60;
  chat.voiceMax = Number(chat.form.dataset.voiceMax) || 120;

  scrollToBottom();
  applyReadReceipts();
  refreshEditButtons();
  updateEmptyState();
  window.setInterval(refreshEditButtons, 1000);

  chat.form.addEventListener("submit", (event) => {
    event.preventDefault();
    submit();
  });
  chat.text.addEventListener("input", () => {
    autogrow();
    updateEmptyState();
  });
  chat.text.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      submit();
    } else if (event.key === "Escape") {
      if (chat.editing) clearEditing();
      clearReply();
    }
  });
  chat.form.querySelector("[data-chat-file]").addEventListener("change", (event) => chooseFile(event.target.files[0]));
  chat.form.querySelector("[data-reply-cancel]").addEventListener("click", clearReply);
  chat.form.querySelector("[data-edit-cancel]").addEventListener("click", clearEditing);
  chat.form.querySelector("[data-attachment-cancel]").addEventListener("click", clearAttachment);
  chat.form.querySelector("[data-chat-mic]").addEventListener("click", startRecording);
  chat.form.querySelector("[data-rec-cancel]").addEventListener("click", () => stopRecording(true));
  chat.form.querySelector("[data-rec-send]").addEventListener("click", () => stopRecording(false));

  chat.thread.addEventListener("click", (event) => {
    const reply = event.target.closest("[data-msg-reply]");
    if (reply) {
      startReply(reply.closest("[data-message]"));
      return;
    }
    const edit = event.target.closest("[data-msg-edit]");
    if (edit) {
      startEdit(edit.closest("[data-message]"));
      return;
    }
    const jump = event.target.closest("[data-jump]");
    if (jump) {
      event.preventDefault();
      jumpTo(jump.dataset.jump);
      return;
    }
    const older = event.target.closest("[data-chat-older]");
    if (older) loadOlder(older);
  });

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) poll();
    else window.clearTimeout(chat.timer);
  });
  window.addEventListener("focus", () => poll());
  chat.timer = window.setTimeout(poll, POLL_MS);
}
