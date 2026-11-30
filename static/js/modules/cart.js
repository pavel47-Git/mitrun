/**
 * Panier :
 * - l'icône panier de l'en-tête [data-cart-open] ouvre uniquement l'aperçu
 *   latéral ; la page complète s'ouvre par « Voir tout le panier » ;
 * - form[data-cart-add] ajoute au panier sans recharger (badge mis à jour) ;
 *   avec data-cart-add="drawer", l'aperçu s'ouvre ensuite ;
 * - form[data-cart-line] (dans l'aperçu) change la quantité ou retire une ligne ;
 * - form[data-autosubmit] (page panier) s'envoie dès que la quantité change.
 */

import { fetchJSON, isSameOrigin, request } from "./http.js";
import { openModal, openRemote } from "./modal.js";
import { toast } from "./toast.js";

function drawer() {
  return document.querySelector("[data-cart-drawer]");
}

function setBadge(count) {
  document.querySelectorAll("[data-cart-badge]").forEach((badge) => {
    badge.textContent = count > 99 ? "99+" : String(count);
    badge.hidden = count <= 0;
    badge.classList.remove("is-bumped");
    // Relance l'animation de la pastille.
    void badge.offsetWidth;
    if (count > 0) badge.classList.add("is-bumped");
  });
  document.querySelectorAll("[data-cart-open]").forEach((link) => {
    link.setAttribute("aria-label", `Panier, ${count} article${count > 1 ? "s" : ""}`);
  });
}

async function loadDrawer() {
  const panel = drawer();
  if (!panel) return;
  const content = panel.querySelector("[data-cart-drawer-content]");
  try {
    const response = await request(panel.dataset.previewUrl);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    content.innerHTML = await response.text();
    const body = content.querySelector("[data-cart-count]");
    if (body) setBadge(Number(body.dataset.cartCount) || 0);
  } catch {
    content.innerHTML = '<p class="cart-drawer__error">Impossible de charger le panier. Vérifie ta connexion.</p>';
  }
}

export async function openCartDrawer() {
  const panel = drawer();
  if (!panel) return false;
  const content = panel.querySelector("[data-cart-drawer-content]");
  if (!panel.open) {
    content.innerHTML = '<div class="modal__loading"><span class="spinner" role="status" aria-label="Chargement"></span></div>';
    openModal(panel);
  }
  await loadDrawer();
  return true;
}

async function submitAdd(form) {
  const button = form.querySelector('[type="submit"]');
  if (button) {
    if (button.disabled) return;
    button.disabled = true;
    button.classList.add("is-loading");
  }
  try {
    const { ok, status, data } = await fetchJSON(form.action, { method: "POST", body: new FormData(form) });
    if (status === 401 && data && data.login_url) {
      openRemote(data.login_url);
      return;
    }
    if (!ok || !data) {
      toast((data && data.error) || "Ajout impossible pour le moment.", "error");
      return;
    }
    setBadge(data.count);
    if (form.dataset.cartAdd === "drawer") {
      await openCartDrawer();
    } else {
      toast(data.message, "success");
    }
    if (button) {
      button.classList.add("is-added");
      window.setTimeout(() => button.classList.remove("is-added"), 1200);
    }
  } catch {
    toast("Connexion impossible. Vérifie ton réseau.", "error");
  } finally {
    if (button) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  }
}

async function submitLine(form, submitter) {
  const body = new FormData(form, submitter || undefined);
  form.querySelectorAll("button").forEach((button) => (button.disabled = true));
  try {
    const { ok, data } = await fetchJSON(form.action, { method: "POST", body });
    if (!ok || !data) {
      toast((data && data.error) || "Modification impossible.", "error");
    } else if (data.message) {
      toast(data.message, "info");
    }
  } catch {
    toast("Connexion impossible. Vérifie ton réseau.", "error");
  }
  await loadDrawer();
}

export function initCart() {
  document.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-cart-open]");
    if (!opener || !drawer()) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    openCartDrawer();
  });

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !isSameOrigin(form.action)) return;
    if (form.matches("[data-cart-add]")) {
      if (document.body.dataset.auth !== "1") return; // [data-requires-auth] ouvre déjà la connexion
      event.preventDefault();
      submitAdd(form);
    } else if (form.matches("[data-cart-line]")) {
      event.preventDefault();
      submitLine(form, event.submitter);
    }
  });

  document.addEventListener("change", (event) => {
    const form = event.target.closest("form[data-autosubmit]");
    if (form && event.target.matches("input, select")) form.requestSubmit();
  });
}
