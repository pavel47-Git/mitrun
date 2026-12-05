/**
 * Carrousels de l'accueil (cahier des charges 4.2) :
 * - [data-carousel3d] « Nos coachs » : rotation continue en 3D ; pause au survol
 *   d'une carte ; souris à gauche ou à droite du centre = rotation dans ce sens ;
 *   glisser au doigt ; clic sur une carte = profil public ; flèches du clavier.
 *   Animations réduites (ou moins de 3 coachs) : simple rangée qui défile.
 * - [data-hcarousel] espaces et boutique : flèches (désactivées aux extrémités),
 *   défilement au doigt ; avec data-autoplay, les cartes avancent seules et
 *   s'arrêtent au survol ou au focus.
 */

import { reducedMotion } from "./motion.js";

// Rotation très lente : un tour complet en 120 s (une carte passe toutes les 10 s avec 12 cartes).
const DEGREES_PER_SECOND = 3;
// Anneau des coachs : au moins 10 cartes (les coachs sont répétés s'il y en a peu),
// séparées par un petit espace régulier. Le rayon découle de cet espace : 32 px donnent
// un cercle environ 6 % plus large qu'avec l'ancien espace de 16 px.
const RING_MIN_CARDS = 10;
const RING_GAP = 32;
// Sur ordinateur (écran d'au moins 1024 px), le cercle est 20 % plus grand ; tablette et mobile ne changent pas.
const DESKTOP_RING = window.matchMedia("(min-width: 1024px)");
const DESKTOP_RING_SCALE = 1.2;
const DRAG_FACTOR = 0.35;
const DRAG_THRESHOLD = 6;

function setupCarousel3d(root) {
  if (root.dataset.c3dReady) return;
  root.dataset.c3dReady = "1";
  const stage = root.querySelector("[data-c3d-stage]");
  const ring = root.querySelector("[data-c3d-ring]");
  const items = [...root.querySelectorAll("[data-c3d-item]")];
  if (reducedMotion.matches || items.length < 3) {
    root.classList.add("is-flat");
    return;
  }

  // Copies décoratives : même ordre que les originaux, ignorées par les lecteurs d'écran et le clavier.
  const originals = items.length;
  const total = originals * Math.ceil(RING_MIN_CARDS / originals);
  for (let index = originals; index < total; index += 1) {
    const copy = items[index % originals].cloneNode(true);
    copy.setAttribute("aria-hidden", "true");
    copy.dataset.c3dCopy = "1";
    copy.querySelectorAll("a, button").forEach((element) => {
      element.tabIndex = -1;
    });
    ring.appendChild(copy);
    items.push(copy);
  }

  const step = 360 / items.length;
  let radius = 0;
  let angle = 0;
  let direction = -1;
  let paused = false;
  let visible = false;
  let last = 0;
  let drag = null;
  let dragged = false;

  const layout = () => {
    const width = items[0].offsetWidth || 250;
    // Rayon de l'anneau : les cartes se suivent, séparées seulement par RING_GAP pixels.
    const scale = DESKTOP_RING.matches ? DESKTOP_RING_SCALE : 1;
    radius = Math.round(((width + RING_GAP) / 2 / Math.tan(Math.PI / items.length)) * scale);
    items.forEach((item, index) => {
      item.style.transform = `rotateY(${index * step}deg) translateZ(${radius}px)`;
    });
  };

  const render = () => {
    ring.style.transform = `translateZ(${-radius}px) rotateY(${angle}deg)`;
    items.forEach((item, index) => {
      const facing = Math.cos(((index * step + angle) * Math.PI) / 180);
      item.style.opacity = String(0.25 + 0.75 * ((facing + 1) / 2));
      item.classList.toggle("is-back", facing < 0.15);
      const link = item.querySelector("a");
      if (link) link.tabIndex = facing > 0.9 && !item.dataset.c3dCopy ? 0 : -1;
    });
  };

  const frame = (now) => {
    const elapsed = last ? Math.min(64, now - last) / 1000 : 0;
    last = now;
    if (visible && !paused && !drag) {
      angle += direction * DEGREES_PER_SECOND * elapsed;
      render();
    }
    window.requestAnimationFrame(frame);
  };

  // Survol d'une carte : pause. Souris à gauche ou à droite du centre : sens de rotation.
  stage.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse" || drag) return;
    const rect = stage.getBoundingClientRect();
    direction = event.clientX < rect.left + rect.width / 2 ? 1 : -1;
    paused = Boolean(event.target.closest("[data-c3d-item]:not(.is-back)"));
  });
  stage.addEventListener("pointerleave", () => {
    paused = false;
  });

  // Glisser (doigt ou souris).
  stage.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    drag = { x: event.clientX, angle, id: event.pointerId };
    dragged = false;
  });
  window.addEventListener("pointermove", (event) => {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.x;
    if (Math.abs(dx) > DRAG_THRESHOLD) {
      dragged = true;
      stage.classList.add("is-dragging");
    }
    if (dragged) {
      angle = drag.angle + dx * DRAG_FACTOR;
      direction = dx < 0 ? -1 : 1;
      render();
    }
  });
  const endDrag = () => {
    drag = null;
    stage.classList.remove("is-dragging");
  };
  window.addEventListener("pointerup", endDrag);
  window.addEventListener("pointercancel", endDrag);
  // Un glissement ne doit pas ouvrir le profil.
  stage.addEventListener(
    "click",
    (event) => {
      if (dragged) {
        event.preventDefault();
        event.stopPropagation();
        dragged = false;
      }
    },
    true,
  );

  // Clavier : une carte par appui.
  root.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    angle = Math.round(angle / step) * step + (event.key === "ArrowLeft" ? step : -step);
    render();
  });
  root.addEventListener("focusin", () => {
    paused = true;
  });
  root.addEventListener("focusout", (event) => {
    if (!root.contains(event.relatedTarget)) paused = false;
  });

  new IntersectionObserver((entries) => {
    visible = entries.some((entry) => entry.isIntersecting);
  }).observe(root);
  window.addEventListener("resize", () => {
    layout();
    render();
  });

  layout();
  render();
  window.requestAnimationFrame(frame);
}

function setupHCarousel(root) {
  if (root.dataset.hcReady) return;
  root.dataset.hcReady = "1";
  const name = root.dataset.hcarousel;
  const track = root.querySelector("[data-hc-track]");
  const prev = document.querySelector(`[data-hc-prev="${name}"]`);
  const next = document.querySelector(`[data-hc-next="${name}"]`);
  const autoplay = Number(root.dataset.autoplay) || 0;
  let timer = 0;
  let hovering = false;
  let visible = false;

  const stepSize = () => {
    const item = track.firstElementChild;
    if (!item) return track.clientWidth;
    const gap = parseFloat(getComputedStyle(track).columnGap) || 0;
    return item.getBoundingClientRect().width + gap;
  };
  const atEnd = () => track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
  const update = () => {
    if (prev) prev.disabled = track.scrollLeft <= 4;
    if (next) next.disabled = !autoplay && atEnd();
  };
  const go = (delta) => {
    if (delta > 0 && atEnd()) {
      track.scrollTo({ left: 0, behavior: "smooth" });
    } else {
      track.scrollBy({ left: delta * stepSize(), behavior: "smooth" });
    }
  };

  prev?.addEventListener("click", () => go(-1));
  next?.addEventListener("click", () => go(1));
  track.addEventListener("scroll", () => window.requestAnimationFrame(update), { passive: true });
  root.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      go(1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      go(-1);
    }
  });

  if (autoplay && !reducedMotion.matches) {
    const tick = () => {
      if (visible && !hovering && !document.hidden) go(1);
    };
    timer = window.setInterval(tick, autoplay);
    root.addEventListener("pointerenter", () => (hovering = true));
    root.addEventListener("pointerleave", () => (hovering = false));
    root.addEventListener("focusin", () => (hovering = true));
    root.addEventListener("focusout", (event) => {
      if (!root.contains(event.relatedTarget)) hovering = false;
    });
    new IntersectionObserver((entries) => {
      visible = entries.some((entry) => entry.isIntersecting);
    }).observe(root);
  }
  root.dataset.hcTimer = String(timer);
  update();
}

export function initCarousels(root = document) {
  root.querySelectorAll?.("[data-carousel3d]").forEach(setupCarousel3d);
  root.querySelectorAll?.("[data-hcarousel]").forEach(setupHCarousel);
}
