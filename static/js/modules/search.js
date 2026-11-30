/**
 * Recherche globale : les résultats se mettent à jour pendant la saisie
 * (après une courte pause), sans recharger la page ; l'adresse suit la saisie.
 * Sans JavaScript, le formulaire s'envoie normalement.
 */

import { request } from "./http.js";

const DELAY = 350;

export function initSearch({ onFragment } = {}) {
  const form = document.querySelector("form[data-live-search]");
  if (!form) return;
  const input = form.querySelector('input[name="q"]');
  const results = document.querySelector("[data-search-results]");
  let timer = 0;
  let sequence = 0;
  let last = input.value.trim();

  const run = async () => {
    const query = input.value.trim();
    if (query === last) return;
    last = query;
    const current = ++sequence;
    results.classList.add("is-loading");
    const params = new URLSearchParams({ q: query, fragment: "1" });
    try {
      const response = await request(`${form.dataset.fragmentUrl}?${params}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const html = await response.text();
      if (current !== sequence) return; // une saisie plus récente a pris le relais
      results.innerHTML = html;
      if (typeof onFragment === "function") onFragment(results);
      const address = query ? `?${new URLSearchParams({ q: query })}` : window.location.pathname;
      window.history.replaceState({}, "", address);
      document.title = query ? `« ${query} » · Recherche · MITRUN` : "Recherche · MITRUN";
    } catch {
      /* réseau coupé : le formulaire reste utilisable */
    } finally {
      if (current === sequence) results.classList.remove("is-loading");
    }
  };

  input.addEventListener("input", () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(run, DELAY);
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    window.clearTimeout(timer);
    last = null;
    run();
  });
  // Curseur en fin de saisie au chargement.
  input.setSelectionRange(input.value.length, input.value.length);
}
