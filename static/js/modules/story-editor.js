/**
 * Éditeur de story plein écran ([data-story-composer], cahier des charges 5.3).
 *
 * Parcours : bouton « + » ([data-story-compose]) → Galerie, Appareil photo
 * (attribut capture) ou Texte → aperçu → Publier. Annuler, Modifier et Publier
 * restent en bas de l'écran, à portée de pouce.
 *
 * Modifier : texte posé sur la story (déplaçable au doigt ou à la souris,
 * redimensionnable par pincement, poignée ou molette, 4 polices, 7 couleurs,
 * fond coloré), emojis, recadrage simple des photos (format + zoom), changer
 * ou retirer le média. Plusieurs fichiers choisis d'un coup = plusieurs
 * stories publiées à la suite ; « Ajouter une autre story » après publication.
 *
 * Les photos sont recadrées et compressées dans le navigateur (JPEG, 1080 px
 * de large au plus) : l'envoi est rapide même en 3G ; le serveur les contrôle
 * et les réencode (apps/core/images.normalize_image). Les vidéos (30 s,
 * 30 Mo) sont envoyées telles quelles. L'envoi affiche sa progression ; en
 * cas d'échec, la story reste dans l'éditeur et « Réessayer » la renvoie.
 */

import { csrfToken } from "./http.js";
import { openModal, openRemote } from "./modal.js";
import { openStoriesOf } from "./stories.js";
import { OVERLAY_COLORS, OVERLAY_FONTS, STORY_BACKGROUNDS, paintOverlay } from "./story-overlays.js";
import { toast } from "./toast.js";

const MB = 1024 * 1024;
const MAX_PHOTO_INPUT = 30 * MB; // avant compression dans le navigateur
const MAX_PHOTO_UPLOAD = 5 * MB; // limite du serveur
const MAX_VIDEO = 30 * MB;
const MAX_VIDEO_SECONDS = 30.5;
const MAX_FILES = 10;
const MAX_OVERLAYS = 12;
const OUT_MAX_WIDTH = 1080;
const OUT_MAX_HEIGHT = 1920;
const UPLOAD_TIMEOUT = 180000;
const EMOJIS = [
  "🔥", "💪", "🏆", "🥇", "⚽", "🏀", "🏃", "🏃‍♀️", "🚴", "🏊", "🥊", "🏋️",
  "🧘", "🎾", "🏐", "⏱️", "🎯", "💯", "⚡", "✨", "🎉", "👏", "🙌", "😍",
  "😂", "😎", "🤩", "❤️", "💚", "📍", "🇨🇲", "☀️",
];
const RATIOS = [
  ["original", "Original", null],
  ["9:16", "Plein écran", 9 / 16],
  ["4:5", "Portrait", 4 / 5],
  ["1:1", "Carré", 1],
  ["16:9", "Paysage", 16 / 9],
];

let dialog = null;
const el = {};
const ed = {
  mode: null, // "photo" | "video" | "text" | null (écran de choix)
  file: null,
  url: "",
  image: null,
  canvas: null,
  crop: { ratio: "original", zoom: 1, cx: 0.5, cy: 0.5 },
  background: "vert",
  overlays: [],
  nodes: [],
  selected: -1,
  dirty: false,
  queue: [],
  total: 0,
  index: 0,
  published: 0,
  xhr: null,
  uploading: false,
  draft: null,
  textTarget: -1,
  lastStyle: { font: "classique", color: "#ffffff", style: "simple" },
  confirmYes: null,
  gesture: null,
  pointers: new Map(),
  frame: 0,
};

const q = (selector) => dialog.querySelector(selector);
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

// --- États de l'écran ------------------------------------------------------------------------------

function setState(state) {
  dialog.dataset.state = state;
  el.start.hidden = state !== "start";
  el.bar.hidden = state === "start";
  el.tools.hidden = state !== "edit";
  el.edit.hidden = state !== "preview";
  el.preview.hidden = state !== "edit";
  if (state !== "edit") select(-1);
}

function setMode(mode) {
  ed.mode = mode;
  showError("");
  dialog.dataset.mode = mode || "";
  dialog.querySelectorAll("[data-sc-only]").forEach((node) => {
    const only = node.dataset.scOnly;
    node.hidden = !(only === mode || (only === "media" && (mode === "photo" || mode === "video")));
  });
  STORY_BACKGROUNDS.forEach(([value]) => el.canvas.classList.remove(`story-bg--${value}`));
  if (mode === "text") el.canvas.classList.add(`story-bg--${ed.background}`);
}

function updateCount() {
  el.count.hidden = ed.total < 2;
  el.count.textContent = `Story ${ed.index} sur ${ed.total}`;
}

function showStartError(message) {
  el.startError.hidden = !message;
  el.startError.textContent = message || "";
}

function showError(message) {
  el.error.hidden = !message;
  el.errorText.textContent = message || "";
}

// --- Média : choix, contrôle, aperçu -------------------------------------------------------------------

function releaseMedia() {
  if (ed.url) URL.revokeObjectURL(ed.url);
  ed.url = "";
  ed.file = null;
  ed.image = null;
  ed.canvas = null;
  el.media.replaceChildren();
  el.backdrop.style.backgroundImage = "";
}

function problemWith(file) {
  if (file.type.startsWith("image/")) {
    return file.size > MAX_PHOTO_INPUT ? `« ${file.name} » est trop lourde (30 Mo au maximum).` : "";
  }
  if (file.type.startsWith("video/")) {
    return file.size > MAX_VIDEO ? `« ${file.name} » dépasse 30 Mo. Raccourcis la vidéo ou choisis-en une autre.` : "";
  }
  return `« ${file.name} » n'est ni une photo ni une vidéo.`;
}

function failLoad(message) {
  releaseMedia();
  if (ed.queue.length) {
    toast(message, "error");
    loadNext();
    return;
  }
  setMode(null);
  setState("start");
  showStartError(message);
}

function loadFiles(list) {
  const files = [...list].filter(Boolean);
  if (!files.length) return;
  if (files.length > MAX_FILES) toast(`${MAX_FILES} stories au maximum d'un coup : les ${MAX_FILES} premières sont gardées.`, "info");
  ed.queue = files.slice(0, MAX_FILES);
  ed.total = ed.queue.length;
  ed.index = 0;
  loadNext();
}

function loadNext() {
  const file = ed.queue.shift();
  if (!file) return;
  ed.index += 1;
  clearOverlays();
  ed.dirty = false;
  setMode(null);
  loadFile(file);
}

function loadFile(file) {
  showStartError("");
  showError("");
  updateCount();
  const problem = problemWith(file);
  if (problem) {
    // « Changer » avec un mauvais fichier : on garde le média actuel.
    if (ed.mode === "photo" || ed.mode === "video") toast(problem, "error");
    else failLoad(problem);
    return;
  }
  releaseMedia();
  ed.file = file;
  ed.url = URL.createObjectURL(file);
  if (file.type.startsWith("video/")) {
    const video = document.createElement("video");
    video.muted = true;
    video.loop = true;
    video.playsInline = true;
    video.autoplay = true;
    video.preload = "metadata";
    video.setAttribute("aria-label", "Aperçu de la vidéo");
    video.addEventListener(
      "loadedmetadata",
      () => {
        if (video.duration > MAX_VIDEO_SECONDS) {
          failLoad(`Vidéo trop longue (${Math.round(video.duration)} s) : 30 secondes au maximum.`);
          return;
        }
        setMode("video");
        setState("preview");
        video.play().catch(() => {});
      },
      { once: true },
    );
    video.addEventListener("error", () => failLoad("Cette vidéo ne peut pas être lue ici. Essaie au format MP4."), { once: true });
    video.src = ed.url;
    el.media.replaceChildren(video);
    return;
  }
  const image = new Image();
  image.decoding = "async";
  image.addEventListener("load", () => {
    ed.image = image;
    ed.crop = { ratio: "original", zoom: 1, cx: 0.5, cy: 0.5 };
    ed.canvas = document.createElement("canvas");
    ed.canvas.setAttribute("role", "img");
    ed.canvas.setAttribute("aria-label", "Aperçu de la photo");
    el.media.replaceChildren(ed.canvas);
    el.backdrop.style.backgroundImage = `url("${ed.url}")`;
    drawPhoto();
    setMode("photo");
    setState("preview");
  }, { once: true });
  image.addEventListener("error", () => failLoad("Impossible de lire cette photo. Choisis une photo JPEG, PNG ou WebP."), { once: true });
  image.src = ed.url;
}

// --- Recadrage (photos) --------------------------------------------------------------------------------

function cropRect() {
  const { naturalWidth: width, naturalHeight: height } = ed.image;
  const preset = RATIOS.find(([value]) => value === ed.crop.ratio);
  const ratio = (preset && preset[2]) || width / height;
  let w = width;
  let h = height;
  if (width / height > ratio) w = height * ratio;
  else h = width / ratio;
  w /= ed.crop.zoom;
  h /= ed.crop.zoom;
  const x = clamp(ed.crop.cx * width - w / 2, 0, width - w);
  const y = clamp(ed.crop.cy * height - h / 2, 0, height - h);
  ed.crop.cx = (x + w / 2) / width;
  ed.crop.cy = (y + h / 2) / height;
  return { x, y, w, h };
}

function drawPhoto() {
  if (!ed.image || !ed.canvas) return;
  const rect = cropRect();
  const scale = Math.min(1, OUT_MAX_WIDTH / rect.w, OUT_MAX_HEIGHT / rect.h);
  ed.canvas.width = Math.max(1, Math.round(rect.w * scale));
  ed.canvas.height = Math.max(1, Math.round(rect.h * scale));
  const context = ed.canvas.getContext("2d");
  context.imageSmoothingQuality = "high";
  context.drawImage(ed.image, rect.x, rect.y, rect.w, rect.h, 0, 0, ed.canvas.width, ed.canvas.height);
}

function scheduleDraw() {
  if (ed.frame) return;
  ed.frame = requestAnimationFrame(() => {
    ed.frame = 0;
    drawPhoto();
  });
}

function renderRatios() {
  el.ratios.replaceChildren(
    ...RATIOS.map(([value, label]) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "sc-chip";
      chip.textContent = label;
      chip.setAttribute("role", "radio");
      chip.setAttribute("aria-checked", String(ed.crop.ratio === value));
      chip.addEventListener("click", () => {
        ed.crop.ratio = value;
        ed.dirty = true;
        renderRatios();
        drawPhoto();
      });
      return chip;
    }),
  );
}

function openCrop() {
  if (ed.mode !== "photo") return;
  select(-1);
  renderRatios();
  el.zoom.value = String(ed.crop.zoom);
  el.cropPanel.hidden = false;
  el.tools.hidden = true;
  el.bar.hidden = true;
  dialog.classList.add("is-cropping");
}

function closeCrop() {
  el.cropPanel.hidden = true;
  dialog.classList.remove("is-cropping");
  setState("edit");
}

// --- Textes et emojis posés sur la story ----------------------------------------------------------------

function clearOverlays() {
  ed.overlays = [];
  ed.nodes = [];
  ed.selected = -1;
  el.layer.replaceChildren();
}

function decorate(index) {
  const node = ed.nodes[index];
  const item = ed.overlays[index];
  paintOverlay(node, item);
  node.tabIndex = 0;
  node.setAttribute("role", "button");
  node.setAttribute(
    "aria-label",
    `${item.type === "text" ? "Texte" : "Emoji"} « ${item.text} » : glisse pour déplacer, pince ou molette pour redimensionner`,
  );
  node.dataset.index = String(index);
  if (index === ed.selected) {
    node.classList.add("is-selected");
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "story-ov__delete";
    remove.dataset.scOvDelete = "";
    remove.setAttribute("aria-label", "Supprimer cet élément");
    remove.textContent = "×";
    const handle = document.createElement("span");
    handle.className = "story-ov__resize";
    handle.dataset.scOvResize = "";
    handle.setAttribute("aria-hidden", "true");
    node.append(remove, handle);
  }
}

function select(index) {
  const previous = ed.selected;
  ed.selected = index;
  if (previous >= 0 && ed.nodes[previous]) decorate(previous);
  if (index >= 0 && ed.nodes[index]) decorate(index);
}

function addOverlay(item) {
  if (ed.overlays.length >= MAX_OVERLAYS) {
    toast(`${MAX_OVERLAYS} textes ou emojis au maximum sur une story.`, "error");
    return;
  }
  ed.overlays.push(item);
  const node = document.createElement("div");
  ed.nodes.push(node);
  el.layer.append(node);
  ed.dirty = true;
  select(ed.overlays.length - 1);
}

function removeOverlay(index) {
  ed.overlays.splice(index, 1);
  ed.nodes.splice(index, 1)[0]?.remove();
  ed.selected = -1;
  ed.nodes.forEach((_, i) => decorate(i));
  ed.dirty = true;
}

function nudge(index, changes) {
  const item = ed.overlays[index];
  Object.assign(item, changes);
  item.x = clamp(item.x, 0.02, 0.98);
  item.y = clamp(item.y, 0.02, 0.98);
  item.size = clamp(item.size, 0.03, 0.5);
  ed.dirty = true;
  decorate(index);
}

// --- Feuille « Texte » -------------------------------------------------------------------------------------

function paintDraft() {
  const draft = ed.draft;
  el.textarea.className = `sc-textarea story-ov--${draft.font} story-ov--${draft.style}`;
  el.textarea.classList.toggle("is-light", ["#ffffff", "#b8ff4f", "#ffd34d", "#5ee7ff"].includes(draft.color));
  el.textarea.style.setProperty("--ov-color", draft.color);
  el.fonts.querySelectorAll("[data-font]").forEach((chip) => chip.setAttribute("aria-checked", String(chip.dataset.font === draft.font)));
  el.colors.querySelectorAll("[data-color]").forEach((chip) => chip.setAttribute("aria-checked", String(chip.dataset.color === draft.color)));
  el.style.setAttribute("aria-pressed", String(draft.style === "fond"));
}

function openTextSheet(index = -1) {
  select(-1);
  ed.textTarget = index;
  const offset = (ed.overlays.length % 4) * 0.08;
  ed.draft =
    index >= 0
      ? { ...ed.overlays[index] }
      : { type: "text", text: "", x: 0.5, y: 0.38 + offset, size: 0.08, ...ed.lastStyle };
  el.textarea.value = ed.draft.text;
  paintDraft();
  el.textSheet.hidden = false;
  if (ed.nodes[index]) ed.nodes[index].hidden = true;
  el.textarea.focus({ preventScroll: true });
}

function closeTextSheet(save) {
  const index = ed.textTarget;
  if (save) {
    const text = el.textarea.value.trim().slice(0, 120);
    const { font, color, style } = ed.draft;
    ed.lastStyle = { font, color, style };
    if (index >= 0) {
      if (text) nudge(index, { ...ed.draft, text });
      else removeOverlay(index);
    } else if (text) {
      addOverlay({ ...ed.draft, text });
    }
  }
  if (ed.nodes[index]) ed.nodes[index].hidden = false;
  el.textSheet.hidden = true;
  ed.textTarget = -1;
  if (dialog.dataset.state !== "edit") setState("edit");
}

function buildTextOptions() {
  el.fonts.replaceChildren(
    ...OVERLAY_FONTS.map(([value, label]) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = `sc-chip story-ov--${value}`;
      chip.dataset.font = value;
      chip.setAttribute("role", "radio");
      chip.textContent = label;
      chip.addEventListener("click", () => {
        ed.draft.font = value;
        paintDraft();
      });
      return chip;
    }),
  );
  el.colors.replaceChildren(
    ...OVERLAY_COLORS.map((color) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "sc-color";
      chip.dataset.color = color;
      chip.setAttribute("role", "radio");
      chip.setAttribute("aria-label", `Couleur ${color}`);
      chip.style.setProperty("--swatch", color);
      chip.addEventListener("click", () => {
        ed.draft.color = color;
        paintDraft();
      });
      return chip;
    }),
  );
  el.emojis.replaceChildren(
    ...EMOJIS.map((emoji) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "sc-emoji";
      button.textContent = emoji;
      button.setAttribute("aria-label", `Ajouter ${emoji}`);
      button.addEventListener("click", () => {
        el.emojiSheet.hidden = true;
        const jitter = () => (Math.random() - 0.5) * 0.2;
        addOverlay({ type: "emoji", text: emoji, x: 0.5 + jitter(), y: 0.5 + jitter(), size: 0.16 });
        if (dialog.dataset.state !== "edit") setState("edit");
      });
      return button;
    }),
  );
  el.backgrounds.replaceChildren(
    ...STORY_BACKGROUNDS.map(([value, label]) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = `sc-bg story-bg--${value}`;
      chip.dataset.background = value;
      chip.setAttribute("role", "radio");
      chip.setAttribute("aria-label", `Fond ${label}`);
      chip.addEventListener("click", () => {
        ed.background = value;
        setMode("text");
        syncBackgrounds();
      });
      return chip;
    }),
  );
}

function syncBackgrounds() {
  el.backgrounds.querySelectorAll("[data-background]").forEach((chip) =>
    chip.setAttribute("aria-checked", String(chip.dataset.background === ed.background)),
  );
}

// --- Gestes : déplacer, pincer, redimensionner, recadrer ------------------------------------------------

function stagePoint(event) {
  const rect = el.stage.getBoundingClientRect();
  return { x: event.clientX, y: event.clientY, rect };
}

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y) || 1;
}

function displayedMediaWidth() {
  const rect = cropRect();
  const width = el.stage.clientWidth;
  const height = el.stage.clientHeight;
  const aspect = rect.w / rect.h;
  return { rect, shown: aspect > width / height ? width : height * aspect };
}

function onPointerDown(event) {
  if (ed.uploading || event.button > 0) return;
  const cropping = dialog.classList.contains("is-cropping");
  const onCanvas = el.canvas.contains(event.target) || event.target === el.stage;
  const node = event.target.closest(".story-ov");
  const track = () => {
    ed.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    el.stage.setPointerCapture(event.pointerId);
  };

  if (cropping) {
    if (!onCanvas) return;
    track();
    startCropGesture();
    event.preventDefault();
    return;
  }
  if (dialog.dataset.state !== "edit") return;

  if (event.target.closest("[data-sc-ov-delete]")) return;
  if (event.target.closest("[data-sc-ov-resize]") && ed.selected >= 0) {
    track();
    const box = ed.nodes[ed.selected].getBoundingClientRect();
    const center = { x: box.left + box.width / 2, y: box.top + box.height / 2 };
    ed.gesture = { type: "resize", center, d0: distance(center, stagePoint(event)), s0: ed.overlays[ed.selected].size };
    event.preventDefault();
    return;
  }
  if (node && node.dataset.index) {
    const index = Number(node.dataset.index);
    const wasSelected = index === ed.selected;
    if (!wasSelected) select(index);
    track();
    startOverlayGesture(wasSelected);
    event.preventDefault();
    return;
  }
  if (ed.pointers.size === 1 && ed.selected >= 0 && ed.gesture && ed.gesture.type === "overlay") {
    // Deuxième doigt posé à côté de l'élément : pincement.
    track();
    startOverlayGesture(true);
    return;
  }
  if (onCanvas) {
    track();
    ed.gesture = { type: "tap", x0: event.clientX, y0: event.clientY };
  }
}

function startOverlayGesture(wasSelected) {
  const item = ed.overlays[ed.selected];
  const points = [...ed.pointers.values()];
  ed.gesture = {
    type: "overlay",
    wasSelected,
    moved: false,
    x0: points[0].x,
    y0: points[0].y,
    ox: item.x,
    oy: item.y,
    d0: points.length > 1 ? distance(points[0], points[1]) : 0,
    s0: item.size,
  };
}

function startCropGesture() {
  const points = [...ed.pointers.values()];
  ed.gesture = {
    type: "crop",
    x0: points[0].x,
    y0: points[0].y,
    cx0: ed.crop.cx,
    cy0: ed.crop.cy,
    d0: points.length > 1 ? distance(points[0], points[1]) : 0,
    z0: ed.crop.zoom,
  };
}

function onPointerMove(event) {
  if (!ed.pointers.has(event.pointerId)) return;
  ed.pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  const gesture = ed.gesture;
  if (!gesture) return;
  const points = [...ed.pointers.values()];
  if (gesture.type === "overlay" && ed.selected >= 0) {
    const rect = el.stage.getBoundingClientRect();
    if (points.length > 1 && gesture.d0) {
      nudge(ed.selected, { size: gesture.s0 * (distance(points[0], points[1]) / gesture.d0) });
      gesture.moved = true;
      return;
    }
    const dx = points[0].x - gesture.x0;
    const dy = points[0].y - gesture.y0;
    if (Math.abs(dx) + Math.abs(dy) > 4) gesture.moved = true;
    if (gesture.moved) nudge(ed.selected, { x: gesture.ox + dx / rect.width, y: gesture.oy + dy / rect.height });
  } else if (gesture.type === "resize" && ed.selected >= 0) {
    nudge(ed.selected, { size: gesture.s0 * (distance(gesture.center, points[0]) / gesture.d0) });
  } else if (gesture.type === "crop" && ed.image) {
    if (points.length > 1 && gesture.d0) {
      setZoom(gesture.z0 * (distance(points[0], points[1]) / gesture.d0));
      return;
    }
    const { rect, shown } = displayedMediaWidth();
    const factor = rect.w / shown;
    ed.crop.cx = gesture.cx0 - ((points[0].x - gesture.x0) * factor) / ed.image.naturalWidth;
    ed.crop.cy = gesture.cy0 - ((points[0].y - gesture.y0) * factor) / ed.image.naturalHeight;
    ed.dirty = true;
    scheduleDraw();
  }
}

function onPointerUp(event) {
  if (!ed.pointers.has(event.pointerId)) return;
  ed.pointers.delete(event.pointerId);
  const gesture = ed.gesture;
  if (ed.pointers.size) {
    // Un doigt reste posé : on repart de sa position.
    if (gesture && gesture.type === "overlay" && ed.selected >= 0) startOverlayGesture(true);
    if (gesture && gesture.type === "crop") startCropGesture();
    return;
  }
  ed.gesture = null;
  if (!gesture || event.type === "pointercancel") return;
  if (gesture.type === "overlay" && !gesture.moved && gesture.wasSelected) {
    const item = ed.overlays[ed.selected];
    if (item && item.type === "text") openTextSheet(ed.selected);
  } else if (gesture.type === "tap") {
    const moved = Math.abs(event.clientX - gesture.x0) + Math.abs(event.clientY - gesture.y0) > 6;
    if (moved) return;
    if (ed.selected >= 0) select(-1);
    else if (ed.mode === "text") openTextSheet(-1);
  }
}

function setZoom(value) {
  ed.crop.zoom = clamp(value, 1, 4);
  el.zoom.value = String(ed.crop.zoom);
  ed.dirty = true;
  scheduleDraw();
}

function onWheel(event) {
  if (dialog.classList.contains("is-cropping")) {
    event.preventDefault();
    setZoom(ed.crop.zoom * (event.deltaY < 0 ? 1.08 : 1 / 1.08));
    return;
  }
  const node = event.target.closest(".story-ov");
  if (!node || dialog.dataset.state !== "edit") return;
  event.preventDefault();
  const index = Number(node.dataset.index);
  if (index !== ed.selected) select(index);
  nudge(index, { size: ed.overlays[index].size * (event.deltaY < 0 ? 1.08 : 1 / 1.08) });
}

function onOverlayKey(event) {
  const node = event.target.closest(".story-ov");
  if (!node || dialog.dataset.state !== "edit") return;
  const index = Number(node.dataset.index);
  const item = ed.overlays[index];
  const step = event.shiftKey ? 0.05 : 0.01;
  const moves = {
    ArrowLeft: { x: item.x - step },
    ArrowRight: { x: item.x + step },
    ArrowUp: { y: item.y - step },
    ArrowDown: { y: item.y + step },
    "+": { size: item.size * 1.1 },
    "=": { size: item.size * 1.1 },
    "-": { size: item.size / 1.1 },
  };
  if (moves[event.key]) {
    event.preventDefault();
    if (index !== ed.selected) select(index);
    nudge(index, moves[event.key]);
    ed.nodes[index].focus({ preventScroll: true });
  } else if (event.key === "Delete" || event.key === "Backspace") {
    event.preventDefault();
    removeOverlay(index);
  } else if (event.key === "Enter" && item.type === "text") {
    event.preventDefault();
    openTextSheet(index);
  }
}

// --- Publication -----------------------------------------------------------------------------------------------

function photoBlob(quality) {
  return new Promise((resolve) => ed.canvas.toBlob(resolve, "image/jpeg", quality));
}

async function buildBody() {
  const body = new FormData();
  body.append("csrfmiddlewaretoken", csrfToken());
  body.append("kind", ed.mode === "text" ? "text" : "photo");
  body.append("background", ed.background);
  body.append(
    "overlays",
    JSON.stringify(ed.overlays.map(({ type, text, x, y, size, color, font, style }) => ({ type, text, x, y, size, color, font, style }))),
  );
  if (ed.mode === "photo") {
    drawPhoto();
    let blob = await photoBlob(0.9);
    if (blob && blob.size > MAX_PHOTO_UPLOAD) blob = await photoBlob(0.78);
    if (!blob) throw new Error("Impossible de préparer la photo. Choisis-la de nouveau.");
    body.append("media", blob, "story.jpg");
  } else if (ed.mode === "video") {
    body.append("media", ed.file, ed.file.name || "story.mp4");
  }
  return body;
}

function setUploading(active, percent = 0) {
  ed.uploading = active;
  el.progress.hidden = !active;
  el.percent.textContent = String(percent);
  el.progressBar.style.transform = `scaleX(${percent / 100})`;
  [el.publish, el.cancel, el.edit, el.preview, el.close].forEach((button) => {
    button.disabled = active;
  });
}

function statusMessage(status, data) {
  if (data && data.error) return data.error;
  if (status === 413) return "Fichier trop lourd pour être envoyé. Choisis une vidéo plus courte.";
  if (status === 429) return "Tu as publié beaucoup de stories d'un coup. Patiente un peu puis réessaie.";
  if (status >= 500) return "Le serveur n'a pas pu publier ta story. Réessaie dans un instant.";
  return "Publication impossible. Réessaie.";
}

async function publish() {
  if (ed.uploading || !ed.mode) return;
  showError("");
  if (ed.mode === "text" && !ed.overlays.length) {
    showError("Écris un texte ou ajoute un emoji avant de publier.");
    return;
  }
  select(-1);
  setUploading(true, 0);
  let body;
  try {
    body = await buildBody();
  } catch (error) {
    setUploading(false);
    showError(error.message);
    return;
  }
  const xhr = new XMLHttpRequest();
  ed.xhr = xhr;
  xhr.open("POST", dialog.dataset.createUrl);
  xhr.timeout = UPLOAD_TIMEOUT;
  xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
  xhr.setRequestHeader("Accept", "application/json");
  xhr.setRequestHeader("X-CSRFToken", csrfToken());
  xhr.upload.addEventListener("progress", (event) => {
    if (event.lengthComputable) setUploading(true, Math.min(99, Math.round((event.loaded / event.total) * 100)));
  });
  xhr.addEventListener("load", () => {
    ed.xhr = null;
    let data = null;
    try {
      data = JSON.parse(xhr.responseText);
    } catch {
      data = null;
    }
    setUploading(false);
    if (xhr.status === 401 && data && data.login_url) {
      close(true);
      openRemote(data.login_url);
      return;
    }
    if (xhr.status >= 200 && xhr.status < 300 && data && data.ok) {
      published(data);
      return;
    }
    showError(statusMessage(xhr.status, data));
  });
  xhr.addEventListener("error", () => {
    ed.xhr = null;
    setUploading(false);
    showError("Connexion impossible. Vérifie ton réseau : ta story est gardée, appuie sur Réessayer.");
  });
  xhr.addEventListener("timeout", () => {
    ed.xhr = null;
    setUploading(false);
    showError("L'envoi prend trop de temps. Vérifie ton réseau puis réessaie.");
  });
  xhr.send(body);
}

function markRailHasStory() {
  document.querySelectorAll("[data-story-rail] .story-chip--me").forEach((chip) => {
    chip.querySelector("[data-story-mine]")?.removeAttribute("hidden");
    chip.querySelector("[data-story-mine-empty]")?.setAttribute("hidden", "");
  });
}

function published() {
  ed.published += 1;
  markRailHasStory();
  releaseMedia();
  clearOverlays();
  ed.dirty = false;
  if (ed.queue.length) {
    toast(`Story ${ed.index} sur ${ed.total} publiée.`, "success");
    loadNext();
    return;
  }
  setMode(null);
  el.bar.hidden = true;
  el.tools.hidden = true;
  el.count.hidden = true;
  el.doneText.textContent =
    ed.published > 1 ? `${ed.published} stories publiées, visibles 24 h.` : "Ta story est visible 24 h par la communauté.";
  el.done.hidden = false;
  el.again.focus({ preventScroll: true });
}

// --- Ouvrir, abandonner, fermer ----------------------------------------------------------------------------------

function askConfirm(message, onYes) {
  el.confirmText.textContent = message;
  ed.confirmYes = onYes;
  el.confirm.hidden = false;
  el.confirmNo.focus({ preventScroll: true });
}

function hasWork() {
  return Boolean(ed.mode) && (ed.dirty || ed.overlays.length > 0);
}

function discardCurrent() {
  releaseMedia();
  clearOverlays();
  ed.dirty = false;
  if (ed.queue.length) {
    loadNext();
    return;
  }
  ed.total = 0;
  updateCount();
  setMode(null);
  setState("start");
}

function cancelCurrent() {
  if (hasWork()) askConfirm("Abandonner cette story ?", discardCurrent);
  else discardCurrent();
}

function close(force = false) {
  if (ed.uploading && !force) return;
  if (!force && (hasWork() || ed.queue.length)) {
    askConfirm(ed.queue.length ? "Abandonner les stories pas encore publiées ?" : "Abandonner cette story ?", () => close(true));
    return;
  }
  if (dialog.open) dialog.close();
}

function closeSheets() {
  let closed = false;
  if (!el.confirm.hidden) {
    el.confirm.hidden = true;
    closed = true;
  } else if (!el.textSheet.hidden) {
    closeTextSheet(false);
    closed = true;
  } else if (!el.emojiSheet.hidden) {
    el.emojiSheet.hidden = true;
    closed = true;
  } else if (dialog.classList.contains("is-cropping")) {
    closeCrop();
    closed = true;
  }
  return closed;
}

function resetAll() {
  ed.xhr?.abort();
  ed.xhr = null;
  releaseMedia();
  clearOverlays();
  ed.queue = [];
  ed.total = 0;
  ed.index = 0;
  ed.dirty = false;
  ed.background = "vert";
  [el.textSheet, el.emojiSheet, el.confirm, el.done, el.cropPanel, el.progress].forEach((node) => {
    node.hidden = true;
  });
  dialog.classList.remove("is-cropping");
  showError("");
  showStartError("");
  setUploading(false);
  updateCount();
  setMode(null);
  setState("start");
  syncBackgrounds();
}

export function openStoryEditor() {
  if (!dialog) return false;
  document.querySelectorAll("dialog[open]").forEach((open) => {
    if (open !== dialog) open.close();
  });
  resetAll();
  ed.published = 0;
  openModal(dialog);
  return true;
}

function startText() {
  showStartError("");
  releaseMedia();
  ed.total = 0;
  updateCount();
  setMode("text");
  syncBackgrounds();
  setState("edit");
  openTextSheet(-1);
}

export function initStoryEditor() {
  dialog = document.querySelector("[data-story-composer]");

  // Le « + » des stories ouvre l'éditeur ; sans éditeur dans la page, la fenêtre classique.
  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-story-compose]");
    if (!trigger) return;
    event.preventDefault();
    if (!openStoryEditor() && trigger.getAttribute("href")) openRemote(trigger.getAttribute("href"));
  });
  if (!dialog) return;

  Object.assign(el, {
    stage: q("[data-sc-stage]"),
    canvas: q("[data-sc-canvas]"),
    backdrop: q("[data-sc-backdrop]"),
    media: q("[data-sc-media]"),
    layer: q("[data-sc-layer]"),
    count: q("[data-sc-count]"),
    close: q("[data-sc-close]"),
    start: q("[data-sc-start]"),
    startError: q("[data-sc-start-error]"),
    tools: q("[data-sc-tools]"),
    backgrounds: q("[data-sc-backgrounds]"),
    cropPanel: q("[data-sc-crop-panel]"),
    ratios: q("[data-sc-ratios]"),
    zoom: q("[data-sc-zoom]"),
    bar: q("[data-sc-bar]"),
    error: q("[data-sc-error]"),
    errorText: q("[data-sc-error-text]"),
    cancel: q("[data-sc-cancel]"),
    edit: q("[data-sc-edit]"),
    preview: q("[data-sc-preview]"),
    publish: q("[data-sc-publish]"),
    textSheet: q("[data-sc-text-sheet]"),
    textarea: q("[data-sc-textarea]"),
    fonts: q("[data-sc-fonts]"),
    colors: q("[data-sc-colors]"),
    style: q("[data-sc-style]"),
    emojiSheet: q("[data-sc-emoji-sheet]"),
    emojis: q("[data-sc-emojis]"),
    progress: q("[data-sc-progress]"),
    percent: q("[data-sc-percent]"),
    progressBar: q("[data-sc-progress-bar]"),
    confirm: q("[data-sc-confirm]"),
    confirmText: q("[data-sc-confirm-text]"),
    confirmNo: q("[data-sc-confirm-no]"),
    done: q("[data-sc-done]"),
    doneText: q("[data-sc-done-text]"),
    again: q("[data-sc-again]"),
  });
  buildTextOptions();

  // Choix du média
  const onPick = (input) => () => {
    loadFiles(input.files);
    input.value = "";
  };
  const pick = q("[data-sc-pick]");
  const camera = q("[data-sc-camera]");
  const replace = q("[data-sc-replace]");
  pick.addEventListener("change", onPick(pick));
  camera.addEventListener("change", onPick(camera));
  replace.addEventListener("change", () => {
    const file = replace.files[0];
    replace.value = "";
    if (!file) return;
    ed.dirty = true;
    loadFile(file); // les textes et emojis posés sont gardés
  });
  q("[data-sc-text-mode]").addEventListener("click", startText);
  ["dragenter", "dragover"].forEach((type) =>
    el.stage.addEventListener(type, (event) => {
      if (dialog.dataset.state !== "start") return;
      event.preventDefault();
      el.stage.classList.add("is-over");
    }),
  );
  ["dragleave", "drop"].forEach((type) =>
    el.stage.addEventListener(type, (event) => {
      el.stage.classList.remove("is-over");
      if (type === "drop" && dialog.dataset.state === "start") {
        event.preventDefault();
        loadFiles(event.dataTransfer?.files || []);
      }
    }),
  );

  // Barre du bas
  el.cancel.addEventListener("click", cancelCurrent);
  el.edit.addEventListener("click", () => setState("edit"));
  el.preview.addEventListener("click", () => setState("preview"));
  el.publish.addEventListener("click", publish);
  q("[data-sc-retry]").addEventListener("click", publish);
  el.close.addEventListener("click", () => close());

  // Outils
  q("[data-sc-add-text]").addEventListener("click", () => openTextSheet(-1));
  q("[data-sc-add-emoji]").addEventListener("click", () => {
    select(-1);
    el.emojiSheet.hidden = false;
    el.emojis.querySelector("button")?.focus({ preventScroll: true });
  });
  q("[data-sc-emoji-close]").addEventListener("click", () => {
    el.emojiSheet.hidden = true;
  });
  q("[data-sc-crop]").addEventListener("click", openCrop);
  q("[data-sc-crop-done]").addEventListener("click", closeCrop);
  q("[data-sc-crop-reset]").addEventListener("click", () => {
    ed.crop = { ratio: "original", zoom: 1, cx: 0.5, cy: 0.5 };
    el.zoom.value = "1";
    renderRatios();
    drawPhoto();
  });
  el.zoom.addEventListener("input", () => setZoom(Number(el.zoom.value)));
  q("[data-sc-remove]").addEventListener("click", () => {
    releaseMedia();
    setMode(null);
    setState("start");
  });

  // Feuille texte
  q("[data-sc-text-ok]").addEventListener("click", () => closeTextSheet(true));
  q("[data-sc-text-cancel]").addEventListener("click", () => closeTextSheet(false));
  el.style.addEventListener("click", () => {
    ed.draft.style = ed.draft.style === "fond" ? "simple" : "fond";
    paintDraft();
  });

  // Confirmation, fin
  el.confirmNo.addEventListener("click", () => {
    el.confirm.hidden = true;
  });
  q("[data-sc-confirm-yes]").addEventListener("click", () => {
    el.confirm.hidden = true;
    const action = ed.confirmYes;
    ed.confirmYes = null;
    if (action) action();
  });
  el.again.addEventListener("click", () => {
    el.done.hidden = true;
    resetAll();
  });
  q("[data-sc-see]").addEventListener("click", () => {
    close(true);
    // Page sans lecteur de stories : on va sur son profil, qui l'ouvre.
    if (document.querySelector("[data-story-viewer]")) openStoriesOf(dialog.dataset.username);
    else window.location.assign(dialog.dataset.profileUrl + "#stories");
  });
  q("[data-sc-finish]").addEventListener("click", () => close(true));

  // Gestes sur la story
  el.stage.addEventListener("pointerdown", onPointerDown);
  el.stage.addEventListener("pointermove", onPointerMove);
  ["pointerup", "pointercancel"].forEach((type) => el.stage.addEventListener(type, onPointerUp));
  el.stage.addEventListener("wheel", onWheel, { passive: false });
  el.layer.addEventListener("keydown", onOverlayKey);
  el.layer.addEventListener("click", (event) => {
    const remove = event.target.closest("[data-sc-ov-delete]");
    if (remove) removeOverlay(Number(remove.closest(".story-ov").dataset.index));
  });

  // Échap : ferme d'abord la feuille ouverte, puis demande confirmation.
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    if (!closeSheets()) close();
  });
  dialog.addEventListener("close", () => {
    ed.xhr?.abort();
    releaseMedia();
    clearOverlays();
    setUploading(false);
  });
}
