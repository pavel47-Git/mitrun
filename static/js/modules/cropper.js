/**
 * Aperçu immédiat et recadrage des photos (1:1, 3:1, 16:10…), sans bibliothèque.
 *
 * <input type="file" data-crop="1:1" data-crop-width="640"
 *        data-crop-preview="#avatar-preview" data-crop-title="Recadrer la photo">
 *
 * Au choix d'un fichier, une fenêtre s'ouvre : on déplace l'image (souris,
 * doigt ou flèches du clavier) et on zoome (curseur, molette, + / -).
 * Le fichier recadré (JPEG) remplace celui du champ ; le serveur le
 * contrôle et le recadre de nouveau par sécurité.
 */

import { toast } from "./toast.js";

const MAX_BYTES = 5 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/png", "image/webp"];

let dialog = null;
let state = null;

function parseRatio(value) {
  const [w, h] = String(value || "1:1").split(":").map(Number);
  return w > 0 && h > 0 ? w / h : 1;
}

function buildDialog() {
  dialog = document.createElement("dialog");
  dialog.className = "modal modal--wide cropper";
  dialog.setAttribute("aria-labelledby", "cropper-title");
  dialog.innerHTML = `
    <div class="modal__panel">
      <div class="modal__header">
        <div>
          <span class="eyebrow">Aperçu</span>
          <h2 class="modal__title" id="cropper-title">Recadrer la photo</h2>
        </div>
        <button class="icon-btn icon-btn--soft" type="button" data-cropper-cancel aria-label="Fermer">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>
        </button>
      </div>
      <div class="modal__body cropper__body">
        <div class="cropper__stage" tabindex="0" role="application"
             aria-label="Zone de recadrage : glissez pour déplacer, flèches du clavier pour ajuster, plus et moins pour zoomer">
          <img class="cropper__img" alt="" draggable="false">
          <div class="cropper__grid" aria-hidden="true"></div>
        </div>
        <label class="cropper__zoom">
          <span>Zoom</span>
          <input type="range" min="1" max="4" step="0.01" value="1" data-cropper-zoom>
        </label>
      </div>
      <div class="modal__footer">
        <button class="btn btn--soft" type="button" data-cropper-cancel>Annuler</button>
        <button class="btn btn--primary" type="button" data-cropper-confirm>Valider le recadrage</button>
      </div>
    </div>`;
  document.body.appendChild(dialog);

  const stage = dialog.querySelector(".cropper__stage");
  const zoom = dialog.querySelector("[data-cropper-zoom]");

  dialog.addEventListener("click", (event) => {
    if (event.target.closest("[data-cropper-cancel]")) finish(null);
    if (event.target.closest("[data-cropper-confirm]")) confirm();
  });
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    finish(null);
  });
  zoom.addEventListener("input", () => setZoom(Number(zoom.value)));

  let drag = null;
  stage.addEventListener("pointerdown", (event) => {
    if (!state) return;
    stage.setPointerCapture(event.pointerId);
    drag = { x: event.clientX, y: event.clientY, ox: state.x, oy: state.y };
  });
  stage.addEventListener("pointermove", (event) => {
    if (!drag || !state) return;
    state.x = drag.ox + (event.clientX - drag.x);
    state.y = drag.oy + (event.clientY - drag.y);
    render();
  });
  const stop = () => {
    drag = null;
  };
  stage.addEventListener("pointerup", stop);
  stage.addEventListener("pointercancel", stop);
  stage.addEventListener(
    "wheel",
    (event) => {
      if (!state) return;
      event.preventDefault();
      setZoom(state.zoom * (event.deltaY < 0 ? 1.06 : 0.94));
    },
    { passive: false },
  );
  stage.addEventListener("keydown", (event) => {
    if (!state) return;
    const step = event.shiftKey ? 30 : 8;
    const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    if (moves[event.key]) {
      event.preventDefault();
      state.x += moves[event.key][0];
      state.y += moves[event.key][1];
      render();
    } else if (event.key === "+" || event.key === "=") {
      setZoom(state.zoom * 1.1);
    } else if (event.key === "-") {
      setZoom(state.zoom / 1.1);
    } else if (event.key === "Enter") {
      confirm();
    }
  });
  window.addEventListener("resize", () => {
    if (state) layout();
  });
}

function stageSize() {
  // Taille réelle de la zone, sans tenir compte des animations : la fenêtre s'ouvre avec un
  // léger zoom (97 % → 100 %). getBoundingClientRect() mesurait la zone rétrécie et l'image,
  // dimensionnée 3 % trop étroite, laissait une bande vide à droite.
  const stage = dialog.querySelector(".cropper__stage");
  return { width: stage.clientWidth, height: stage.clientHeight };
}

function clamp() {
  const { width, height } = stageSize();
  const scale = state.base * state.zoom;
  const w = state.image.naturalWidth * scale;
  const h = state.image.naturalHeight * scale;
  state.x = Math.min(0, Math.max(width - w, state.x));
  state.y = Math.min(0, Math.max(height - h, state.y));
}

function render() {
  clamp();
  const img = dialog.querySelector(".cropper__img");
  const scale = state.base * state.zoom;
  img.style.width = `${state.image.naturalWidth * scale}px`;
  img.style.height = `${state.image.naturalHeight * scale}px`;
  img.style.transform = `translate(${state.x}px, ${state.y}px)`;
}

function layout() {
  const { width, height } = stageSize();
  const previous = state.base;
  state.base = Math.max(width / state.image.naturalWidth, height / state.image.naturalHeight);
  if (!previous) {
    const scale = state.base * state.zoom;
    state.x = (width - state.image.naturalWidth * scale) / 2;
    state.y = (height - state.image.naturalHeight * scale) / 2;
  }
  render();
}

function setZoom(value) {
  const { width, height } = stageSize();
  const next = Math.min(4, Math.max(1, value));
  const oldScale = state.base * state.zoom;
  const newScale = state.base * next;
  // Zoom centré sur le milieu de la zone.
  const cx = (width / 2 - state.x) / oldScale;
  const cy = (height / 2 - state.y) / oldScale;
  state.zoom = next;
  state.x = width / 2 - cx * newScale;
  state.y = height / 2 - cy * newScale;
  dialog.querySelector("[data-cropper-zoom]").value = String(next);
  render();
}

function confirm() {
  if (!state) return;
  const { width, height } = stageSize();
  const scale = state.base * state.zoom;
  const outWidth = state.outWidth;
  const outHeight = Math.round(outWidth / state.ratio);
  const canvas = document.createElement("canvas");
  canvas.width = outWidth;
  canvas.height = outHeight;
  const context = canvas.getContext("2d");
  context.imageSmoothingQuality = "high";
  context.drawImage(state.image, -state.x / scale, -state.y / scale, width / scale, height / scale, 0, 0, outWidth, outHeight);
  canvas.toBlob((blob) => finish(blob), "image/jpeg", 0.9);
}

function finish(blob) {
  if (!state) return;
  const { resolve, url } = state;
  state = null;
  URL.revokeObjectURL(url);
  dialog.close();
  document.body.classList.remove("is-locked");
  resolve(blob);
}

export function openCropper(file, { ratio = 1, outWidth = 1200, title = "Recadrer la photo" } = {}) {
  if (!dialog) buildDialog();
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      state = { image, url, resolve, ratio, outWidth, zoom: 1, base: 0, x: 0, y: 0 };
      dialog.querySelector("#cropper-title").textContent = title;
      const stage = dialog.querySelector(".cropper__stage");
      // Largeur limitée pour que la hauteur tienne dans 60 % de l'écran sans déformer le format.
      stage.style.aspectRatio = String(ratio);
      stage.style.width = `min(100%, ${(60 * ratio).toFixed(2)}vh)`;
      dialog.querySelector(".cropper__img").src = url;
      dialog.querySelector("[data-cropper-zoom]").value = "1";
      dialog.showModal();
      document.body.classList.add("is-locked");
      window.requestAnimationFrame(() => {
        layout();
        stage.focus({ preventScroll: true });
      });
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      toast("Impossible de lire cette image. Essayez une photo JPEG ou PNG.", "error");
      resolve(null);
    };
    image.src = url;
  });
}

function showPreview(selector, blob) {
  const preview = selector ? document.querySelector(selector) : null;
  if (!preview) return;
  preview.src = URL.createObjectURL(blob);
  preview.hidden = false;
  preview.classList.remove("photo-mono");
  const fallback = preview.parentElement && preview.parentElement.querySelector("[data-avatar-fallback]");
  if (fallback) fallback.hidden = true;
}

function setup(input) {
  if (input.dataset.cropReady) return;
  input.dataset.cropReady = "true";
  input.addEventListener("change", async () => {
    const file = input.files && input.files[0];
    if (!file) return;
    if (!ACCEPTED.includes(file.type)) {
      toast("Format non accepté : choisissez une photo JPEG, PNG ou WebP.", "error");
      input.value = "";
      return;
    }
    if (file.size > MAX_BYTES * 4) {
      toast("Cette photo est trop lourde (20 Mo maximum avant recadrage).", "error");
      input.value = "";
      return;
    }
    const blob = await openCropper(file, {
      ratio: parseRatio(input.dataset.crop),
      outWidth: Number(input.dataset.cropWidth) || 1200,
      title: input.dataset.cropTitle || "Recadrer la photo",
    });
    if (!blob) {
      input.value = "";
      return;
    }
    if (blob.size > MAX_BYTES) {
      toast("La photo recadrée dépasse 5 Mo. Choisissez une image plus légère.", "error");
      input.value = "";
      return;
    }
    const name = file.name.replace(/\.[^.]+$/, "") + ".jpg";
    const transfer = new DataTransfer();
    transfer.items.add(new File([blob], name, { type: "image/jpeg" }));
    input.files = transfer.files;
    showPreview(input.dataset.cropPreview, blob);
    toast("Aperçu mis à jour. Pensez à enregistrer.", "success");
  });
}

export function initCroppers(root = document) {
  root.querySelectorAll('input[type="file"][data-crop]').forEach(setup);
}
