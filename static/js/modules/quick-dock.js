/**
 * Bouton flottant « + » de l'en-tête : il regroupe les icônes de la barre
 * (thème, recherche, notifications, messages, panier) et les déploie.
 *
 * - Souris : ouverture au survol ; à la sortie, le menu reste ouvert 1,5 s
 *   (un retour sur le bouton ou une icône annule la fermeture).
 * - Toucher et clavier : ouverture / fermeture par le bouton, fermeture par
 *   un toucher à l'extérieur ou la touche Échap ; flèches pour passer d'une icône à l'autre.
 * - Pastille globale : somme des pastilles visibles des icônes regroupées. Elle suit
 *   en direct les compteurs existants (cloche, messages, panier) sans les modifier :
 *   on observe simplement leurs pastilles.
 */

const CLOSE_DELAY = 1500;

/** Valeur affichée par une pastille (« 99+ » compte pour 99) ; 0 si elle est masquée. */
function badgeValue(badge) {
  if (badge.hidden) return 0;
  const value = Number.parseInt(badge.textContent.replace(/\D/g, ""), 10);
  return Number.isFinite(value) && value > 0 ? value : 0;
}

function initDock(dock) {
  const toggle = dock.querySelector("[data-quick-dock-toggle]");
  const panel = dock.querySelector("[data-quick-dock-panel]");
  const total = dock.querySelector("[data-quick-dock-badge]");
  if (!toggle || !panel) return;
  const items = () => [...panel.querySelectorAll("a[href], button:not([disabled])")].filter((element) => element.offsetParent !== null);
  let timer = 0;
  let openedByHover = false;

  // Les icônes sont décalées une à une à l'ouverture (délai en CSS via --i, posé en CSSOM : CSP).
  [...panel.children].forEach((element, index) => element.style.setProperty("--i", String(index)));

  const isOpen = () => dock.classList.contains("is-open");
  const cancelClose = () => {
    window.clearTimeout(timer);
    timer = 0;
  };
  const open = ({ hover = false } = {}) => {
    cancelClose();
    if (!isOpen()) openedByHover = hover;
    dock.classList.add("is-open");
    toggle.setAttribute("aria-expanded", "true");
  };
  const close = ({ focusToggle = false } = {}) => {
    cancelClose();
    if (!isOpen()) return;
    dock.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
    openedByHover = false;
    if (focusToggle) toggle.focus();
  };

  // Souris : survol du bouton ET des icônes déployées (le panneau fait partie du même bloc).
  dock.addEventListener("pointerenter", (event) => {
    if (event.pointerType === "mouse") open({ hover: true });
  });
  dock.addEventListener("pointerleave", (event) => {
    if (event.pointerType !== "mouse" || !isOpen()) return;
    cancelClose();
    timer = window.setTimeout(() => close(), CLOSE_DELAY);
  });

  toggle.addEventListener("click", (event) => {
    event.stopPropagation();
    // Un clic juste après l'ouverture au survol confirme l'ouverture au lieu de refermer.
    if (isOpen() && openedByHover) {
      openedByHover = false;
      return;
    }
    if (isOpen()) {
      close();
    } else {
      open();
      // Ouverture au clavier : la première icône reçoit le focus.
      if (event.detail === 0) items()[0]?.focus();
    }
  });

  // Toucher ou clic à l'extérieur : fermeture.
  document.addEventListener("pointerdown", (event) => {
    if (isOpen() && !dock.contains(event.target)) close();
  });

  dock.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && isOpen()) {
      event.preventDefault();
      close({ focusToggle: true });
      return;
    }
    if (!isOpen() || !["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const list = items();
    if (!list.length) return;
    event.preventDefault();
    const index = list.indexOf(document.activeElement);
    let next = 0;
    if (event.key === "ArrowDown") next = index < 0 ? 0 : (index + 1) % list.length;
    if (event.key === "ArrowUp") next = index <= 0 ? list.length - 1 : index - 1;
    if (event.key === "End") next = list.length - 1;
    list[next].focus();
  });

  // Le focus quitte le bloc (Tab) : on referme.
  dock.addEventListener("focusout", (event) => {
    if (isOpen() && event.relatedTarget && !dock.contains(event.relatedTarget)) close();
  });

  if (!total) return;
  const badges = [...panel.querySelectorAll(".icon-btn__badge")];
  const update = () => {
    const sum = badges.reduce((acc, badge) => acc + badgeValue(badge), 0);
    total.hidden = sum <= 0;
    total.textContent = sum > 99 ? "99+" : String(sum);
    toggle.setAttribute(
      "aria-label",
      sum > 0 ? `Raccourcis : ${sum} élément${sum > 1 ? "s" : ""} en attente (notifications, messages, panier)` : "Raccourcis",
    );
  };
  update();
  const observer = new MutationObserver(update);
  badges.forEach((badge) => observer.observe(badge, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ["hidden"] }));
}

export function initQuickDock() {
  document.querySelectorAll("[data-quick-dock]").forEach(initDock);
}
