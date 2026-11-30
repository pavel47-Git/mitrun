/**
 * En-tête : état au défilement, menu mobile (☰) et menus déroulants.
 */

const DESKTOP_QUERY = window.matchMedia("(min-width: 1081px)");

function initHeaderScroll() {
  const header = document.querySelector("[data-header]");
  if (!header) return;
  const update = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
  update();
  window.addEventListener("scroll", update, { passive: true });
}

function initDrawer() {
  const toggle = document.querySelector("[data-menu-toggle]");
  const drawer = document.querySelector("[data-drawer]");
  if (!toggle || !drawer) return;

  const setOpen = (open) => {
    drawer.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Fermer le menu" : "Ouvrir le menu");
    document.body.classList.toggle("is-locked", open);
    drawer.inert = !open;
  };

  drawer.inert = true;
  toggle.addEventListener("click", () => setOpen(!drawer.classList.contains("is-open")));
  drawer.addEventListener("click", (event) => {
    if (event.target.closest("a")) setOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && drawer.classList.contains("is-open")) {
      setOpen(false);
      toggle.focus();
    }
  });
  DESKTOP_QUERY.addEventListener("change", (event) => {
    if (event.matches) setOpen(false);
  });
}

function closeAllDropdowns(except = null) {
  document.querySelectorAll("[data-dropdown].is-open").forEach((dropdown) => {
    if (dropdown === except) return;
    dropdown.classList.remove("is-open");
    const button = dropdown.querySelector("[data-dropdown-toggle]");
    if (button) button.setAttribute("aria-expanded", "false");
  });
}

function initDropdowns() {
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-dropdown-toggle]");
    if (button) {
      const dropdown = button.closest("[data-dropdown]");
      const open = !dropdown.classList.contains("is-open");
      closeAllDropdowns(dropdown);
      dropdown.classList.toggle("is-open", open);
      button.setAttribute("aria-expanded", String(open));
      if (open) {
        const first = dropdown.querySelector('[role="menuitem"]');
        if (first) first.focus({ preventScroll: true });
      }
      return;
    }
    if (!event.target.closest("[data-dropdown-menu]")) closeAllDropdowns();
  });

  document.addEventListener("keydown", (event) => {
    const openDropdown = document.querySelector("[data-dropdown].is-open");
    if (!openDropdown) return;
    const items = [...openDropdown.querySelectorAll('[role="menuitem"]')];
    const index = items.indexOf(document.activeElement);
    if (event.key === "Escape") {
      closeAllDropdowns();
      const button = openDropdown.querySelector("[data-dropdown-toggle]");
      if (button) button.focus();
    } else if (event.key === "ArrowDown" && items.length) {
      event.preventDefault();
      items[(index + 1) % items.length].focus();
    } else if (event.key === "ArrowUp" && items.length) {
      event.preventDefault();
      items[(index - 1 + items.length) % items.length].focus();
    }
  });
}

export function initNav() {
  initHeaderScroll();
  initDrawer();
  initDropdowns();
}
