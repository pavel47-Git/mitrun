/**
 * Back-office de l'équipe : menu latéral repliable sur mobile, filtres appliqués
 * dès qu'une liste change, graphiques du pilotage (mêmes graphiques SVG que
 * l'espace pro, sans bibliothèque) et confirmation avant les décisions sensibles.
 */

import { formatNumber } from "./charts.js";
import { fetchJSON } from "./http.js";
import { barChart, lineChart } from "./pro-stats.js";

const LIVE_MS = 30000;

function initNavToggle() {
  const toggle = document.querySelector("[data-bo-nav-toggle]");
  const nav = document.querySelector("[data-bo-nav]");
  if (!toggle || !nav) return;
  toggle.addEventListener("click", () => {
    const open = !nav.classList.contains("is-open");
    nav.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", String(open));
  });
}

function initAutoSubmit() {
  document.querySelectorAll("[data-bo-autosubmit]").forEach((select) => {
    select.addEventListener("change", () => {
      const form = select.form;
      if (!form) return;
      // Changer de filtre ramène à la première page.
      form.querySelector('input[name="page"]')?.remove();
      form.requestSubmit();
    });
  });
}

function renderPilot(root, data) {
  const { series } = data;
  const volume = root.querySelector('[data-bo-chart="volume"]');
  if (volume) barChart(volume, series.days, series.volume, "XAF de paiements");
  const commissions = root.querySelector('[data-bo-chart="commissions"]');
  if (commissions) barChart(commissions, series.days, series.commissions, "XAF de commissions");
  const growth = root.querySelector('[data-bo-chart="growth"]');
  if (growth) {
    lineChart(growth, series.days, [
      { key: "activity", label: "nouveau(x) membre(s)", values: series.members },
      { key: "visits", label: "publication(s)", values: series.posts },
    ]);
  }
}

function initPilot() {
  const root = document.querySelector("[data-bo-pilot]");
  const source = document.getElementById("bo-pilot-data");
  if (!root || !source) return;
  const data = JSON.parse(source.textContent);
  renderPilot(root, data);
  let timer = 0;
  window.addEventListener("resize", () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => renderPilot(root, data), 200);
  });
}

function initConfirmations() {
  // Les décisions « danger » (désactiver, masquer, refuser, revenir à l'original) demandent une confirmation.
  document.querySelectorAll(".bo-main form").forEach((form) => {
    const button = form.querySelector("button.bo-danger, button.btn--danger");
    if (!button || form.hasAttribute("data-modal-form")) return;
    form.addEventListener("submit", (event) => {
      const label = button.textContent.trim().replace(/\s+/g, " ");
      // eslint-disable-next-line no-alert
      if (!window.confirm(`${label} : confirmer ?`)) event.preventDefault();
    });
  });
}

/** Centre de contrôle : chiffres clés rafraîchis toutes les 30 s, en pause quand l'onglet est caché. */
function initLive() {
  const root = document.querySelector("[data-live-root]");
  if (!root || !root.dataset.liveUrl) return;
  const pill = root.querySelector("[data-live-pill]");
  const stamp = root.querySelector("[data-live-time]");
  let timer = 0;

  const refresh = async () => {
    window.clearTimeout(timer);
    if (!document.hidden) {
      pill?.classList.add("is-refreshing");
      try {
        const { ok, data } = await fetchJSON(root.dataset.liveUrl);
        if (ok && data?.values) {
          Object.entries(data.values).forEach(([key, value]) => {
            root.querySelectorAll(`[data-live="${key}"]`).forEach((element) => {
              const text = formatNumber(value);
              if (element.textContent !== text) {
                element.textContent = text;
                element.classList.remove("is-updated");
                void element.offsetWidth;
                element.classList.add("is-updated");
              }
            });
          });
          if (stamp && data.updated_at) stamp.textContent = data.updated_at;
        }
      } catch {
        /* nouvel essai au prochain tour */
      } finally {
        pill?.classList.remove("is-refreshing");
      }
    }
    timer = window.setTimeout(refresh, LIVE_MS);
  };

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
  timer = window.setTimeout(refresh, LIVE_MS);
}

/** Liste déroulante longue (ex. événements) : un champ de recherche au-dessus filtre ses choix. */
function initFilterableSelects() {
  document.querySelectorAll("select[data-bo-filterable]").forEach((select) => {
    const search = document.createElement("input");
    search.type = "search";
    search.className = "input bo-select-search";
    search.placeholder = select.dataset.boFilterable || "Rechercher…";
    search.setAttribute("aria-label", search.placeholder);
    search.setAttribute("aria-controls", select.id);
    select.parentNode.insertBefore(search, select);
    // Recherche sans accents ni majuscules : « yaounde » trouve « Yaoundé ».
    const normalize = (text) => text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
    search.addEventListener("input", () => {
      const words = normalize(search.value).split(/\s+/).filter(Boolean);
      let firstMatch = null;
      [...select.options].forEach((option) => {
        if (!option.value) return;
        const match = words.every((word) => normalize(option.text).includes(word));
        option.hidden = !match;
        if (match && !firstMatch) firstMatch = option;
      });
      // Le premier résultat est présélectionné quand le choix actuel ne correspond plus à la recherche.
      const current = select.selectedOptions[0];
      if (words.length && firstMatch && (!current || !current.value || current.hidden)) select.value = firstMatch.value;
    });
  });
}

export function initBackoffice() {
  if (!document.querySelector(".bo")) return;
  initNavToggle();
  initAutoSubmit();
  initFilterableSelects();
  initPilot();
  initConfirmations();
  initLive();
}
