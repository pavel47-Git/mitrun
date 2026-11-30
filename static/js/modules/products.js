/**
 * Produits :
 * - cartes [data-photos] : après 1/3 s de survol, les photos défilent en boucle ;
 * - galerie [data-gallery] de la page produit : miniatures, flèches, clavier ;
 * - sélecteur de quantité [data-qty], recopié dans « Acheter maintenant » ;
 * - formulaire produit [data-product-form] : précision de la catégorie
 *   « Autre » et aperçu des photos supplémentaires (8 au maximum).
 */

import { reducedMotion } from "./motion.js";
import { toast } from "./toast.js";

const HOVER_DELAY = 333;
const CYCLE_EVERY = 900;
const MAX_EXTRA = 8;

function setupCard(media) {
  if (media.dataset.photosReady) return;
  media.dataset.photosReady = "1";
  const photos = (media.dataset.photos || "").split("|").filter(Boolean);
  if (photos.length < 2) return;
  const img = media.querySelector(".product-card__img");
  const dots = [...media.querySelectorAll(".product-card__dots span")];
  let index = 0;
  let delay = null;
  let timer = null;

  const show = (next) => {
    index = next % photos.length;
    img.src = photos[index];
    dots.forEach((dot, i) => dot.classList.toggle("is-on", i === Math.min(index, dots.length - 1)));
  };
  const stop = () => {
    window.clearTimeout(delay);
    window.clearInterval(timer);
    delay = timer = null;
    if (index !== 0) show(0);
  };
  const start = () => {
    if (reducedMotion.matches || delay || timer) return;
    // Préchargement discret des photos suivantes.
    photos.slice(1).forEach((url) => {
      const preload = new Image();
      preload.src = url;
    });
    delay = window.setTimeout(() => {
      show(index + 1);
      timer = window.setInterval(() => show(index + 1), CYCLE_EVERY);
    }, HOVER_DELAY);
  };
  const card = media.closest(".product-card") || media;
  card.addEventListener("pointerenter", (event) => {
    if (event.pointerType === "mouse") start();
  });
  card.addEventListener("pointerleave", stop);
  card.addEventListener("focusin", start);
  card.addEventListener("focusout", (event) => {
    if (!card.contains(event.relatedTarget)) stop();
  });
}

function setupGallery(gallery) {
  if (gallery.dataset.galleryReady) return;
  gallery.dataset.galleryReady = "1";
  const main = gallery.querySelector("[data-gallery-main]");
  const thumbs = [...gallery.querySelectorAll("[data-gallery-thumb]")];
  const counter = gallery.querySelector("[data-gallery-count]");
  if (!main || thumbs.length < 2) return;
  let index = 0;

  const show = (next) => {
    index = (next + thumbs.length) % thumbs.length;
    main.src = thumbs[index].dataset.galleryThumb;
    thumbs.forEach((thumb, i) => {
      thumb.classList.toggle("is-current", i === index);
      if (i === index) thumb.setAttribute("aria-current", "true");
      else thumb.removeAttribute("aria-current");
    });
    if (counter) counter.textContent = `${index + 1} / ${thumbs.length}`;
  };
  thumbs.forEach((thumb, i) => thumb.addEventListener("click", () => show(i)));
  gallery.querySelector("[data-gallery-prev]")?.addEventListener("click", () => show(index - 1));
  gallery.querySelector("[data-gallery-next]")?.addEventListener("click", () => show(index + 1));
  gallery.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") show(index - 1);
    if (event.key === "ArrowRight") show(index + 1);
  });
}

function setupQuantity(box) {
  if (box.dataset.qtyReady) return;
  box.dataset.qtyReady = "1";
  const input = box.querySelector("[data-qty-input]");
  const mirrors = document.querySelectorAll("[data-qty-mirror]");
  const clamp = () => {
    const min = Number(input.min) || 1;
    const max = Number(input.max) || 99;
    const value = Math.min(max, Math.max(min, Math.round(Number(input.value) || min)));
    input.value = String(value);
    mirrors.forEach((mirror) => (mirror.value = String(value)));
    box.querySelectorAll("[data-qty-step]").forEach((button) => {
      const step = Number(button.dataset.qtyStep);
      button.disabled = (step < 0 && value <= min) || (step > 0 && value >= max);
    });
  };
  box.querySelectorAll("[data-qty-step]").forEach((button) => {
    button.addEventListener("click", () => {
      input.value = String((Number(input.value) || 1) + Number(button.dataset.qtyStep));
      clamp();
    });
  });
  input.addEventListener("change", clamp);
  clamp();
}

function setupProductForm(form) {
  if (form.dataset.productReady) return;
  form.dataset.productReady = "1";
  const category = form.querySelector("select[data-other-category]");
  const otherField = form.querySelector("[data-other-field]");
  if (category && otherField) {
    const toggle = () => {
      const isOther = category.value !== "" && category.value === category.dataset.otherCategory;
      otherField.hidden = !isOther;
      const input = otherField.querySelector("input");
      if (input) input.required = isOther;
    };
    category.addEventListener("change", toggle);
    toggle();
  }

  const extra = form.querySelector("input[data-extra-photos]");
  const preview = form.querySelector("[data-extra-preview]");
  if (extra && preview) {
    extra.addEventListener("change", () => {
      preview.querySelectorAll("img").forEach((img) => URL.revokeObjectURL(img.src));
      preview.innerHTML = "";
      const kept = form.querySelectorAll('input[name="remove_images"]:not(:checked)').length;
      const files = [...extra.files];
      if (kept + files.length > MAX_EXTRA) {
        toast(`${MAX_EXTRA} photos supplémentaires au maximum : tu peux encore en ajouter ${Math.max(0, MAX_EXTRA - kept)}.`, "error");
        extra.value = "";
        return;
      }
      files.forEach((file) => {
        const item = document.createElement("li");
        item.className = "extra-photos__item";
        const img = document.createElement("img");
        img.src = URL.createObjectURL(file);
        img.alt = file.name;
        item.append(img);
        preview.append(item);
      });
    });
  }
}

export function initProducts(root = document) {
  root.querySelectorAll(".product-card__media[data-photos]").forEach(setupCard);
  root.querySelectorAll("[data-gallery]").forEach(setupGallery);
  root.querySelectorAll("[data-qty]").forEach(setupQuantity);
  root.querySelectorAll("[data-product-form]").forEach(setupProductForm);
}
