/**
 * Bouton retour fixe : revient à la page précédente du site,
 * ou à l'accueil si l'on vient d'ailleurs.
 */

import { isSameOrigin } from "./http.js";

export function initBackButton() {
  const button = document.querySelector("[data-back-button]");
  if (!button) return;
  button.addEventListener("click", () => {
    const cameFromSite = document.referrer && isSameOrigin(document.referrer);
    if (cameFromSite && window.history.length > 1) {
      window.history.back();
    } else {
      window.location.assign(button.dataset.fallback || "/");
    }
  });
}
