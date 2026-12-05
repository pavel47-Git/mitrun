/**
 * Lecteur de stories plein écran (cahier des charges 5.3) :
 * - barres de progression, avance automatique (5 s, ou durée de la vidéo) ;
 * - clic à gauche / à droite, flèches du clavier, maintien appuyé = pause ;
 * - glisser à gauche / à droite = membre suivant / précédent, vers le bas = fermer ;
 * - enchaînement sur le membre suivant du bandeau ;
 * - textes et emojis posés sur la story (story-overlays.js), fond flou derrière
 *   les photos horizontales, attente du chargement, message en cas d'échec ;
 * - auteur en haut à droite, cliquable ; réactions emoji en bas ;
 * - l'auteur voit les vues (et les réactions) et peut supprimer sa story ;
 * - une story vue passe en gris dans le bandeau à la fermeture.
 * Ouverture : [data-story-open="pseudo"] (bandeau) ; avec data-story-wall, toutes
 * les stories du membre, y compris les expirées (« Revoir les stories »).
 */

import { fetchJSON, request } from "./http.js";
import { openModal, openRemote } from "./modal.js";
import { renderOverlays } from "./story-overlays.js";
import { toast } from "./toast.js";

const PHOTO_SECONDS = 5;
const HOLD_DELAY = 220;
const SWIPE_X = 60;
const SWIPE_DOWN = 90;

const state = {
  dialog: null,
  queue: [],
  queueIndex: 0,
  wall: false,
  data: null,
  index: 0,
  start: 0,
  elapsed: 0,
  duration: PHOTO_SECONDS,
  paused: false,
  frame: 0,
  video: null,
  holdTimer: 0,
  heldForPause: false,
  finishedAuthors: new Set(),
  changed: false,
  ready: false,
  swipe: null,
  swiped: false,
};

const $ = (selector) => state.dialog.querySelector(selector);

function feedUrl(username) {
  const base = state.dialog.dataset.feedUrl.replace("__user__", encodeURIComponent(username));
  return state.wall ? `${base}?mur=1` : base;
}

function stopTimer() {
  cancelAnimationFrame(state.frame);
  state.frame = 0;
}

function setBar(index, ratio) {
  const bar = $("[data-story-bars]").children[index];
  if (bar) bar.firstElementChild.style.transform = `scaleX(${Math.max(0, Math.min(1, ratio))})`;
}

function tick() {
  if (state.paused) return;
  if (!state.ready) {
    // Photo encore en chargement : le compte à rebours attend.
    state.start = performance.now() - state.elapsed * 1000;
    state.frame = requestAnimationFrame(tick);
    return;
  }
  let ratio;
  if (state.video) {
    const total = state.video.duration || state.duration;
    ratio = total ? state.video.currentTime / total : 0;
  } else {
    state.elapsed = (performance.now() - state.start) / 1000;
    ratio = state.elapsed / state.duration;
  }
  setBar(state.index, ratio);
  if (ratio >= 1 && !state.video) {
    next();
    return;
  }
  state.frame = requestAnimationFrame(tick);
}

function setPaused(paused) {
  if (state.paused === paused) return;
  state.paused = paused;
  $("[data-story-paused]").hidden = !paused;
  if (paused) {
    stopTimer();
    if (state.video) state.video.pause();
  } else {
    if (state.video) {
      state.video.play().catch(() => {});
    } else {
      state.start = performance.now() - state.elapsed * 1000;
    }
    state.frame = requestAnimationFrame(tick);
  }
}

function renderBars() {
  const bars = $("[data-story-bars]");
  bars.innerHTML = "";
  state.data.stories.forEach(() => {
    const bar = document.createElement("span");
    bar.className = "story-viewer__bar";
    bar.append(document.createElement("span"));
    bars.append(bar);
  });
}

function renderAuthor() {
  const { author } = state.data;
  const link = $("[data-story-author]");
  link.href = author.url;
  link.setAttribute("aria-label", `Profil de ${author.name}`);
  $("[data-story-name]").textContent = author.name;
  const avatar = $("[data-story-avatar]");
  avatar.innerHTML = "";
  if (author.avatar) {
    const img = document.createElement("img");
    img.src = author.avatar;
    img.alt = "";
    if (author.avatar_mono) img.className = "photo-mono";
    avatar.append(img);
  } else {
    avatar.textContent = author.initials;
  }
}

function renderReactions(story) {
  const box = $("[data-story-reactions]");
  box.hidden = !state.data.can_react;
  if (!state.data.can_react) return;
  box.innerHTML = "";
  state.data.reactions.forEach((emoji) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `story-viewer__reaction${story.reaction === emoji ? " is-on" : ""}`;
    button.textContent = emoji;
    button.setAttribute("aria-label", `Réagir ${emoji}`);
    button.setAttribute("aria-pressed", String(story.reaction === emoji));
    button.addEventListener("click", () => react(story, emoji));
    box.append(button);
  });
}

function markViewed(story) {
  const token = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const body = new FormData();
  body.append("csrfmiddlewaretoken", token);
  request(story.view_url, { method: "POST", body }).catch(() => {});
}

function show(index) {
  stopTimer();
  if (state.video) {
    state.video.pause();
    state.video = null;
  }
  const stories = state.data.stories;
  state.index = index;
  const story = stories[index];
  [...$("[data-story-bars]").children].forEach((bar, i) => {
    bar.classList.toggle("is-done", i < index);
    bar.firstElementChild.style.transform = i < index ? "scaleX(1)" : "scaleX(0)";
  });
  $("[data-story-when]").textContent = story.expired ? `${story.when} · archivée` : story.when;

  renderMedia(story);
  renderReactions(story);
  const owner = $("[data-story-owner]");
  owner.hidden = !story.delete_url;
  $("[data-story-views]").hidden = !state.data.is_owner;
  $("[data-story-add]").hidden = !state.data.is_owner;
  $("[data-story-views-count]").textContent = String(story.views);
  const report = $("[data-story-report]");
  report.hidden = !story.report_url;
  if (story.report_url) {
    report.href = story.report_url;
    report.dataset.modalUrl = story.report_url;
  }
  $("[data-story-sheet]").hidden = true;

  markViewed(story);
  if (index === stories.length - 1) state.finishedAuthors.add(state.data.author.username);

  state.paused = false;
  $("[data-story-paused]").hidden = true;
  state.elapsed = 0;
  state.start = performance.now();
  state.frame = requestAnimationFrame(tick);
}

function setLoading(loading) {
  state.ready = !loading;
  $("[data-story-loading]").hidden = !loading;
}

function mediaFailed() {
  setLoading(false);
  $("[data-story-error]").hidden = false;
}

function renderMedia(story) {
  const media = $("[data-story-media]");
  const backdrop = $("[data-story-backdrop]");
  media.innerHTML = "";
  backdrop.style.backgroundImage = "";
  $("[data-story-error]").hidden = true;
  renderOverlays($("[data-story-layer]"), story.overlays || []);
  state.duration = PHOTO_SECONDS;
  if (story.kind === "video") {
    setLoading(true);
    const video = document.createElement("video");
    video.playsInline = true;
    video.autoplay = true;
    video.preload = "auto";
    video.setAttribute("aria-label", `Vidéo de ${state.data.author.name}`);
    video.addEventListener("ended", () => next());
    video.addEventListener("playing", () => setLoading(false));
    video.addEventListener("loadeddata", () => setLoading(false), { once: true });
    video.addEventListener("error", () => {
      state.video = null;
      mediaFailed();
    });
    video.src = story.url;
    state.duration = story.duration || 30;
    state.video = video;
    media.append(video);
    video.play().catch(() => {
      video.muted = true;
      video.play().catch(() => {});
    });
  } else if (story.kind === "photo") {
    setLoading(true);
    const img = document.createElement("img");
    img.alt = story.text ? `Story de ${state.data.author.name} : ${story.text}` : `Story de ${state.data.author.name}`;
    img.decoding = "async";
    img.addEventListener("load", () => setLoading(false), { once: true });
    img.addEventListener("error", mediaFailed, { once: true });
    img.src = story.url;
    backdrop.style.backgroundImage = `url("${story.url}")`;
    media.append(img);
  } else {
    setLoading(false);
    const text = document.createElement("p");
    text.className = `story-viewer__text story-bg--${story.background}`;
    // Avec des textes posés, le fond seul ; sinon le texte centré (anciennes stories).
    if (!(story.overlays || []).length) text.textContent = story.text;
    else text.setAttribute("aria-label", story.text);
    media.append(text);
  }
}

async function loadAuthor(position, { last = false } = {}) {
  const username = state.queue[position];
  if (!username) {
    close();
    return;
  }
  state.queueIndex = position;
  stopTimer();
  try {
    const { ok, data } = await fetchJSON(feedUrl(username));
    if (!ok || !data || !data.stories.length) {
      if (position + 1 < state.queue.length) loadAuthor(position + 1);
      else close();
      return;
    }
    state.data = data;
    renderAuthor();
    renderBars();
    show(last ? data.stories.length - 1 : 0);
  } catch {
    toast("Impossible de charger les stories. Vérifie ta connexion puis réessaie.", "error");
    close();
  }
}

function nextAuthor() {
  if (state.queueIndex + 1 < state.queue.length) loadAuthor(state.queueIndex + 1);
  else close();
}

function prevAuthor() {
  if (state.queueIndex > 0) loadAuthor(state.queueIndex - 1);
  else show(0);
}

function next() {
  if (!state.data) return;
  if (state.index + 1 < state.data.stories.length) show(state.index + 1);
  else if (state.queueIndex + 1 < state.queue.length) loadAuthor(state.queueIndex + 1);
  else close();
}

function prev() {
  if (!state.data) return;
  if (state.index > 0) show(state.index - 1);
  else if (state.queueIndex > 0) loadAuthor(state.queueIndex - 1, { last: true });
  else show(0);
}

async function react(story, emoji) {
  const token = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const body = new FormData();
  body.append("csrfmiddlewaretoken", token);
  body.append("emoji", emoji);
  const { ok, status, data } = await fetchJSON(story.react_url, { method: "POST", body });
  if (status === 401 && data && data.login_url) {
    close();
    openRemote(data.login_url);
    return;
  }
  if (!ok || !data) {
    toast((data && data.error) || "Réaction impossible.", "error");
    return;
  }
  story.reaction = data.emoji;
  renderReactions(story);
  toast(data.message, "success");
}

async function showViewers() {
  const story = state.data.stories[state.index];
  if (!story.viewers_url) return;
  setPaused(true);
  const sheet = $("[data-story-sheet]");
  const list = $("[data-story-viewers]");
  list.innerHTML = "";
  sheet.hidden = false;
  try {
    const { ok, data } = await fetchJSON(story.viewers_url);
    if (!ok || !data) throw new Error("refus");
    $("[data-story-sheet-count]").textContent = `${data.count} personne${data.count > 1 ? "s" : ""}`;
    if (!data.viewers.length) {
      const empty = document.createElement("li");
      empty.className = "muted";
      empty.textContent = "Personne n'a encore vu cette story.";
      list.append(empty);
    }
    data.viewers.forEach((viewer) => {
      const item = document.createElement("li");
      item.className = "story-viewer__viewer";
      const link = document.createElement("a");
      link.href = viewer.url;
      const avatar = document.createElement("span");
      avatar.className = "avatar avatar--sm";
      if (viewer.avatar) {
        const img = document.createElement("img");
        img.src = viewer.avatar;
        img.alt = "";
        if (viewer.avatar_mono) img.className = "photo-mono";
        avatar.append(img);
      } else {
        avatar.textContent = viewer.initials;
      }
      const name = document.createElement("span");
      name.textContent = viewer.name;
      const when = document.createElement("small");
      when.textContent = ` · ${viewer.when}`;
      name.append(when);
      link.append(avatar, name);
      item.append(link);
      if (viewer.reaction) {
        const reaction = document.createElement("span");
        reaction.className = "story-viewer__viewer-reaction";
        reaction.textContent = viewer.reaction;
        reaction.setAttribute("aria-label", `A réagi ${viewer.reaction}`);
        item.append(reaction);
      }
      list.append(item);
    });
  } catch {
    toast("Impossible de charger la liste des vues.", "error");
  }
}

async function deleteCurrent() {
  const story = state.data.stories[state.index];
  setPaused(true);
  if (!window.confirm("Supprimer cette story ? Elle disparaîtra aussi de ton profil.")) {
    setPaused(false);
    return;
  }
  const token = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const body = new FormData();
  body.append("csrfmiddlewaretoken", token);
  const { ok, data } = await fetchJSON(story.delete_url, { method: "POST", body });
  if (!ok) {
    toast((data && data.error) || "Suppression impossible.", "error");
    setPaused(false);
    return;
  }
  toast("Story supprimée.", "info");
  state.changed = true;
  state.data.stories.splice(state.index, 1);
  if (!state.data.stories.length) {
    close();
    return;
  }
  renderBars();
  show(Math.min(state.index, state.data.stories.length - 1));
}

function close() {
  if (state.dialog && state.dialog.open) state.dialog.close();
}

function onClosed() {
  stopTimer();
  if (state.video) state.video.pause();
  state.video = null;
  $("[data-story-media]").innerHTML = "";
  $("[data-story-layer]").replaceChildren();
  $("[data-story-backdrop]").style.backgroundImage = "";
  // Un membre dont on a tout vu passe en gris dans le bandeau (sauf soi).
  if (!state.wall) {
    state.finishedAuthors.forEach((username) => {
      document.querySelectorAll(`[data-story-rail] [data-story-open="${CSS.escape(username)}"]`).forEach((chip) => {
        if (!chip.closest(".story-chip--me")) chip.classList.add("is-seen");
      });
    });
  }
  state.finishedAuthors.clear();
  if (state.changed) window.location.reload();
}

function open(trigger) {
  state.wall = trigger.hasAttribute("data-story-wall");
  const rail = trigger.closest("[data-story-rail]");
  const start = trigger.dataset.storyOpen;
  state.queue =
    rail && !state.wall
      ? [...rail.querySelectorAll("[data-story-open]:not([hidden])")].map((node) => node.dataset.storyOpen)
      : [start];
  state.queue = [...new Set(state.queue)];
  state.changed = false;
  openModal(state.dialog);
  loadAuthor(Math.max(0, state.queue.indexOf(start)));
}

/** Ouvre les stories d'un membre (par exemple les siennes, juste après publication). */
export function openStoriesOf(username, { wall = false } = {}) {
  if (!state.dialog || !username) return;
  state.wall = wall;
  state.queue = [username];
  state.changed = false;
  openModal(state.dialog);
  loadAuthor(0);
}

function onSwipeStart(event) {
  if (event.target.closest(".story-viewer__top a, .story-viewer__top button, .story-viewer__foot, .story-viewer__sheet, .story-viewer__error")) return;
  state.swipe = { id: event.pointerId, x: event.clientX, y: event.clientY };
  state.swiped = false;
}

function onSwipeEnd(event) {
  const swipe = state.swipe;
  state.swipe = null;
  if (!swipe || swipe.id !== event.pointerId || event.type === "pointercancel") return;
  const dx = event.clientX - swipe.x;
  const dy = event.clientY - swipe.y;
  if (Math.abs(dx) > SWIPE_X && Math.abs(dx) > Math.abs(dy)) {
    state.swiped = true;
    if (dx < 0) nextAuthor();
    else prevAuthor();
  } else if (dy > SWIPE_DOWN && dy > Math.abs(dx)) {
    state.swiped = true;
    close();
  }
}

export function initStories() {
  state.dialog = document.querySelector("[data-story-viewer]");
  if (!state.dialog) return;

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-story-open]");
    if (trigger) {
      event.preventDefault();
      open(trigger);
    }
  });

  const navButtons = [$("[data-story-prev]"), $("[data-story-next]")];
  navButtons.forEach((button) => {
    button.addEventListener("pointerdown", () => {
      state.heldForPause = false;
      state.holdTimer = window.setTimeout(() => {
        state.heldForPause = true;
        setPaused(true);
      }, HOLD_DELAY);
    });
    ["pointerup", "pointerleave", "pointercancel"].forEach((type) =>
      button.addEventListener(type, () => {
        window.clearTimeout(state.holdTimer);
        if (state.heldForPause && type !== "pointerleave") setPaused(false);
      }),
    );
    button.addEventListener("click", (event) => {
      if (state.swiped) {
        state.swiped = false;
        event.preventDefault();
        return;
      }
      if (state.heldForPause) {
        state.heldForPause = false;
        event.preventDefault();
        return;
      }
      if (button.hasAttribute("data-story-prev")) prev();
      else next();
    });
  });

  $("[data-story-close]").addEventListener("click", close);
  $("[data-story-views]").addEventListener("click", showViewers);
  $("[data-story-delete]").addEventListener("click", deleteCurrent);
  $("[data-story-sheet-close]").addEventListener("click", () => {
    $("[data-story-sheet]").hidden = true;
    setPaused(false);
  });
  $("[data-story-report]").addEventListener("click", () => setPaused(true));
  $("[data-story-retry]").addEventListener("click", () => show(state.index));
  const stage = $("[data-story-stage]");
  stage.addEventListener("pointerdown", onSwipeStart);
  ["pointerup", "pointercancel"].forEach((type) => stage.addEventListener(type, onSwipeEnd));
  state.dialog.addEventListener("close", onClosed);

  state.dialog.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      next();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      prev();
    } else if (event.key === " " && !event.target.closest("button, a")) {
      event.preventDefault();
      setPaused(!state.paused);
    }
  });

  // Profil ouvert avec #stories (après « Voir ma story ») : le lecteur démarre seul.
  const fromHash = window.location.hash === "#stories" && document.getElementById("stories");
  if (fromHash && fromHash.matches("[data-story-open]")) open(fromHash);

  document.addEventListener("visibilitychange", () => {
    if (document.hidden && state.dialog.open) setPaused(true);
  });
}
