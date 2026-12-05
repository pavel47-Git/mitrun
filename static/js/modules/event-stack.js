/**
 * Section « Événements » de l'accueil : cartes empilées au défilement, sur le modèle de la
 * section « Études de cas » de bigtee.dev.
 *
 * Le CSS rend chaque carte collante (sticky) sur un écran entier, décalée de 28 px sous la
 * précédente. Ce module ajoute, en suivant le défilement :
 * - la réduction des cartes déjà posées : sur la progression de toute la pile (de son haut
 *   au haut de l'écran jusqu'à sa fin au bas de l'écran), la carte n° i (de 0 à n-1) passe
 *   de 100 % à 1 - (n - i) × 5 %, à partir de la progression i / n ;
 * - le « dézoom » de la photo de chaque carte (130 % → 100 %) pendant qu'elle monte, du bas
 *   de l'écran jusqu'à sa place.
 * Rien n'est animé si le système demande des animations réduites, ni quand l'écran est trop
 * bas pour empiler (les cartes se suivent alors simplement).
 */

import { reducedMotion } from "./motion.js";

const SCALE_STEP = 0.05;
const ZOOM_FROM = 1.3;

const clamp01 = (value) => Math.min(1, Math.max(0, value));

function initStack(stack) {
  const slots = [...stack.querySelectorAll("[data-stack-slot]")];
  const cards = slots.map((slot) => slot.querySelector("[data-stack-card]"));
  const zooms = slots.map((slot) => slot.querySelector("[data-stack-zoom]"));
  const count = slots.length;
  let frame = 0;
  let visible = false;

  const isStacked = () => slots[0] && getComputedStyle(slots[0]).position === "sticky";

  function reset() {
    cards.forEach((card) => card && (card.style.transform = ""));
    zooms.forEach((zoom) => zoom && (zoom.style.transform = "none"));
  }

  /**
   * Chaque carte occupe un écran entier ; sous la dernière, le bas de cet écran reste vide
   * (très visible avec une ou deux cartes, surtout sur téléphone). La pile est donc
   * raccourcie d'autant par le bas : la section suivante arrive juste après la dernière carte.
   */
  function trimBottom() {
    const slot = slots[slots.length - 1];
    const card = cards[cards.length - 1];
    if (!slot || !card || !isStacked()) {
      stack.style.marginBottom = "";
      return;
    }
    const empty = slot.clientHeight - (card.offsetTop + card.offsetHeight);
    stack.style.marginBottom = empty > 0 ? `${-Math.round(empty)}px` : "";
  }

  function render() {
    frame = 0;
    if (reducedMotion.matches || !isStacked()) {
      reset();
      return;
    }
    const viewport = window.innerHeight;
    const box = stack.getBoundingClientRect();
    const distance = box.height - viewport;
    const progress = distance > 0 ? clamp01(-box.top / distance) : 1;

    slots.forEach((slot, index) => {
      const card = cards[index];
      const zoom = zooms[index];
      const start = index / count;
      const target = 1 - (count - index) * SCALE_STEP;
      const local = progress <= start ? 0 : (progress - start) / (1 - start);
      if (card) card.style.transform = `scale(${(1 + (target - 1) * local).toFixed(4)})`;
      // Position du créneau (et non de la carte, déjà collée) : 0 quand il entre par le bas, 1 en haut.
      if (zoom) {
        const rise = clamp01(1 - slot.getBoundingClientRect().top / viewport);
        zoom.style.transform = `scale(${(ZOOM_FROM - (ZOOM_FROM - 1) * rise).toFixed(4)})`;
      }
    });
  }

  const schedule = () => {
    if (visible && !frame) frame = window.requestAnimationFrame(render);
  };

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(
      (entries) => {
        visible = entries.some((entry) => entry.isIntersecting);
        if (visible) schedule();
      },
      { rootMargin: "100px 0px" },
    ).observe(stack);
  } else {
    visible = true;
  }
  window.addEventListener("scroll", schedule, { passive: true });
  window.addEventListener("resize", () => {
    trimBottom();
    schedule();
  });
  reducedMotion.addEventListener?.("change", () => {
    visible = true;
    schedule();
  });
  trimBottom();
  render();
}

export function initEventStacks(root = document) {
  root.querySelectorAll("[data-event-stack]:not([data-stack-ready])").forEach((stack) => {
    stack.dataset.stackReady = "1";
    initStack(stack);
  });
}
