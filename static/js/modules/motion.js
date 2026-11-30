/**
 * Animations : apparition au défilement, compteurs animés.
 * Tout est désactivé si le système demande des animations réduites.
 */

export const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

const numberFormat = new Intl.NumberFormat("fr-FR");
// Séparateur des milliers identique au serveur : espace insécable (l'espace fine n'existe pas dans la police).
const formatter = { format: (value) => numberFormat.format(value).replace(/ /g, " ") };

function revealAll(elements) {
  elements.forEach((element) => element.classList.add("is-visible"));
}

export function initReveal(root = document) {
  const elements = [...root.querySelectorAll("[data-reveal]:not(.is-visible)")];
  if (!elements.length) return;
  if (reducedMotion.matches || !("IntersectionObserver" in window)) {
    revealAll(elements);
    return;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -8% 0px", threshold: 0.12 },
  );
  elements.forEach((element) => observer.observe(element));
}

function animateCounter(element) {
  const target = Number(element.dataset.countTo);
  const suffix = element.dataset.countSuffix || "";
  if (!Number.isFinite(target)) return;
  if (reducedMotion.matches || target === 0) {
    element.textContent = `${formatter.format(target)}${suffix}`;
    return;
  }
  const duration = 1400;
  const start = performance.now();
  const step = (now) => {
    const progress = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    element.textContent = `${formatter.format(Math.round(target * eased))}${suffix}`;
    if (progress < 1) window.requestAnimationFrame(step);
  };
  window.requestAnimationFrame(step);
}

export function initCounters(root = document) {
  const counters = [...root.querySelectorAll("[data-count-to]:not([data-counted])")];
  if (!counters.length) return;
  counters.forEach((counter) => {
    counter.dataset.counted = "true";
  });
  if (!("IntersectionObserver" in window)) {
    counters.forEach(animateCounter);
    return;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        animateCounter(entry.target);
        observer.unobserve(entry.target);
      });
    },
    { threshold: 0.4 },
  );
  counters.forEach((counter) => observer.observe(counter));
}

/** Met en pause les animations SVG (SMIL) si le système le demande. */
export function initSvgMotion(root = document) {
  const apply = () => {
    root.querySelectorAll("svg[data-animated]").forEach((svg) => {
      if (reducedMotion.matches) svg.pauseAnimations();
      else svg.unpauseAnimations();
    });
  };
  apply();
  reducedMotion.addEventListener("change", apply);
}
