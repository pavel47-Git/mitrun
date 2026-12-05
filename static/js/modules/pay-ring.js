/**
 * Anneau de texte 3D de la carte « Paiement » (accueil) : la phrase, répétée, est posée lettre
 * par lettre sur le pourtour d'un cylindre invisible, incliné, qui tourne sur lui-même.
 *
 * Chaque lettre a deux faces dos à dos : la face extérieure (noire) se voit quand la lettre est
 * à l'avant de l'anneau, la face intérieure (gris foncé, en miroir) quand elle passe à l'arrière,
 * comme si l'on voyait l'intérieur de l'anneau à travers le vide. La rotation et l'inclinaison
 * sont en CSS (home.css) ; ce module mesure les lettres, choisit la taille du texte pour que la
 * phrase, écrite exactement deux fois, fasse un tour complet, place les lettres et centre l'anneau.
 */

const SEPARATOR = " • ";
const REPEATS = 2; // la phrase fait exactement deux fois le tour : grandes lettres, bien lisibles

function measureWidths(ring, text) {
  const probe = document.createElement("div");
  probe.className = "pay-ring__probe";
  const spans = [...text].map((char) => {
    const span = document.createElement("span");
    span.textContent = char;
    probe.appendChild(span);
    return span;
  });
  ring.appendChild(probe);
  const widths = spans.map((span) => span.getBoundingClientRect().width / 100);
  probe.remove();
  return widths; // largeur de chaque caractère pour une taille de 1 px
}

const EDGE = 16; // marge minimale entre l'anneau et les bords de la carte, le titre ou « 3 clics »

/** Boîte occupée à l'écran par les lettres (l'anneau est symétrique : elle ne change pas en tournant). */
function lettersBox(ring) {
  let top = Infinity;
  let bottom = -Infinity;
  ring.querySelectorAll(".pay-ring__face").forEach((face) => {
    const rect = face.getBoundingClientRect();
    if (!rect.height) return;
    top = Math.min(top, rect.top);
    bottom = Math.max(bottom, rect.bottom);
  });
  return Number.isFinite(top) ? { top, bottom, height: bottom - top } : null;
}

/** Espace libre entre le haut de la carte (« Paiement ») et le bas (« 3 clics »). */
function freeSpace(ring) {
  const above = ring.previousElementSibling?.getBoundingClientRect();
  const below = ring.nextElementSibling?.getBoundingClientRect();
  const box = ring.getBoundingClientRect();
  return { top: above ? above.bottom : box.top, bottom: below ? below.top : box.bottom };
}

/**
 * Construit l'anneau aussi grand que la carte le permet, puis le centre verticalement entre
 * « Paiement » et « 3 clics » : s'il est trop haut pour l'espace libre, il est reconstruit plus petit.
 */
function layout(ring) {
  ring.style.setProperty("--ring-shift", "0px");
  const width = ring.getBoundingClientRect().width;
  if (!width) return;
  build(ring, Math.min(width - EDGE * 2, 380));
  const space = freeSpace(ring);
  const room = space.bottom - space.top - EDGE * 2;
  let letters = lettersBox(ring);
  if (!letters) return;
  if (letters.height > room && room > 40) {
    const current = parseFloat(ring.style.getPropertyValue("--ring-diameter"));
    build(ring, Math.max(110, current * (room / letters.height) * 0.98));
    letters = lettersBox(ring);
    if (!letters) return;
  }
  const shift = (space.top + space.bottom) / 2 - (letters.top + letters.bottom) / 2;
  ring.style.setProperty("--ring-shift", `${shift.toFixed(1)}px`);
}

function build(ring, diameter) {
  const spin = ring.querySelector("[data-pay-ring-spin]");
  if (!spin) return;
  diameter = Math.max(110, diameter);
  const circumference = Math.PI * diameter;
  const phrase = `${ring.dataset.text || ""}${SEPARATOR}`.toUpperCase();
  const unit = measureWidths(ring, phrase);
  const phraseWidth = unit.reduce((sum, width) => sum + width, 0);
  if (!phraseWidth) return;

  // Taille des lettres choisie pour que les deux phrases remplissent le tour, sans vide.
  const repeats = REPEATS;
  const fontSize = circumference / (phraseWidth * repeats);
  const radius = diameter / 2;

  ring.style.setProperty("--ring-font", `${fontSize.toFixed(2)}px`);
  ring.style.setProperty("--ring-diameter", `${(radius * 2).toFixed(1)}px`);

  const fragment = document.createDocumentFragment();
  let offset = 0;
  for (let round = 0; round < repeats; round += 1) {
    [...phrase].forEach((char, index) => {
      const width = unit[index] * fontSize;
      const angle = ((offset + width / 2) / circumference) * 360;
      offset += width;
      if (char === " ") return;
      const letter = document.createElement("span");
      letter.className = char === "•" ? "pay-ring__char pay-ring__char--dot" : "pay-ring__char";
      letter.style.width = `${width.toFixed(2)}px`;
      letter.style.marginLeft = `${(-width / 2).toFixed(2)}px`;
      letter.style.transform = `rotateY(${angle.toFixed(3)}deg) translateZ(${radius.toFixed(2)}px)`;
      const outside = document.createElement("span");
      outside.className = "pay-ring__face pay-ring__face--out";
      outside.textContent = char;
      const inside = document.createElement("span");
      inside.className = "pay-ring__face pay-ring__face--in";
      inside.textContent = char;
      letter.append(outside, inside);
      fragment.appendChild(letter);
    });
  }
  spin.replaceChildren(fragment);
  ring.classList.add("is-ready");
}

export function initPayRings(root = document) {
  root.querySelectorAll("[data-pay-ring]:not([data-ring-ready])").forEach((ring) => {
    ring.dataset.ringReady = "1";
    let lastWidth = 0;
    let lastHeight = 0;
    let timer = 0;
    const rebuild = () => {
      const { width, height } = ring.getBoundingClientRect();
      if (Math.abs(width - lastWidth) < 2 && Math.abs(height - lastHeight) < 2) return;
      lastWidth = width;
      lastHeight = height;
      layout(ring);
    };
    // Les mesures attendent la police du site, sinon les lettres seraient mal espacées.
    (document.fonts?.ready || Promise.resolve()).then(rebuild);
    if ("ResizeObserver" in window) {
      new ResizeObserver(() => {
        window.clearTimeout(timer);
        timer = window.setTimeout(rebuild, 120);
      }).observe(ring);
    }
    // Hors de l'écran, la rotation se met en pause.
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((entries) => {
        ring.classList.toggle("is-paused", !entries.some((entry) => entry.isIntersecting));
      }).observe(ring);
    }
  });
}
