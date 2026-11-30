/**
 * Compteur de la cloche mis à jour en direct : le navigateur interroge le
 * serveur toutes les 30 secondes, et se met en pause quand l'onglet est caché.
 */

import { fetchJSON } from "./http.js";

const INTERVAL = 30000;

function render(badge, count) {
  badge.hidden = count <= 0;
  badge.textContent = count > 99 ? "99+" : String(count);
  const link = badge.closest("[data-notif-link]");
  if (link) {
    link.setAttribute("aria-label", count > 0 ? `Notifications : ${count} non lue${count > 1 ? "s" : ""}` : "Notifications");
  }
}

export function initNotifications() {
  const link = document.querySelector("[data-notif-link]");
  const badge = link && link.querySelector("[data-notif-badge]");
  if (!link || !badge) return;
  const url = link.dataset.notifCountUrl;
  let timer = null;

  const refresh = async () => {
    try {
      const { ok, data } = await fetchJSON(url);
      if (ok && data && typeof data.unread === "number") render(badge, data.unread);
    } catch {
      // Réseau indisponible : on réessaiera au prochain tour.
    }
  };

  const start = () => {
    if (timer) return;
    timer = window.setInterval(refresh, INTERVAL);
  };
  const stop = () => {
    window.clearInterval(timer);
    timer = null;
  };

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stop();
    } else {
      refresh();
      start();
    }
  });
  start();
}
