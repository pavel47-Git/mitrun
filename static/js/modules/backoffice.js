/**
 * Back-office de l'équipe : menu latéral repliable sur mobile (avec recherche de
 * rubrique), filtres appliqués dès qu'une liste change, graphiques du pilotage
 * (mêmes graphiques SVG que l'espace pro, sans bibliothèque), fenêtre de
 * confirmation avant les décisions sensibles, boutons « en cours » pendant
 * l'envoi, et aperçu immédiat des images (nouveau fichier, couleur / noir et blanc).
 */

import { columnChart, formatNumber, parseDay } from "./charts.js";
import { fetchJSON } from "./http.js";
import { closeModal, openModal } from "./modal.js";

const MONO = "photo-mono";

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

const pilotLong = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/** Pilotage : graphiques à colonnes, la date exacte (« 01/12 ») sous chaque barre. */
function renderPilot(root, data) {
  const { series } = data;
  const labels = series.days.map((iso) => iso.slice(8, 10) + "/" + iso.slice(5, 7));
  const titles = series.days.map((iso) => capitalize(pilotLong.format(parseDay(iso))));
  const base = { labels, titles, x_title: "Jour" };
  const volume = root.querySelector('[data-bo-chart="volume"]');
  if (volume) columnChart(volume, { ...base, unit: "XAF", y_title: "XAF", series: [{ label: "Paiements", values: series.volume, tone: "lime" }] });
  const commissions = root.querySelector('[data-bo-chart="commissions"]');
  if (commissions) columnChart(commissions, { ...base, unit: "XAF", y_title: "XAF", series: [{ label: "Commissions", values: series.commissions, tone: "violet" }] });
  const growth = root.querySelector('[data-bo-chart="growth"]');
  if (growth) {
    columnChart(growth, {
      ...base,
      y_title: "Nombre",
      series: [
        { label: "Nouveaux membres", values: series.members, tone: "lime" },
        { label: "Publications", values: series.posts, tone: "amber" },
      ],
    });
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

/** Bouton « en cours » : désactivé, avec un indicateur, le temps que la page suivante arrive. */
function setBusy(button) {
  if (!button || button.classList.contains("is-busy")) return;
  button.classList.add("is-busy");
  button.setAttribute("aria-busy", "true");
  const label = button.dataset.boBusy;
  if (label) {
    button.dataset.boIdle = button.innerHTML;
    button.textContent = label;
  }
  const spinner = document.createElement("span");
  spinner.className = "bo-spinner";
  spinner.setAttribute("aria-hidden", "true");
  button.prepend(spinner);
  // Désactivé au tour suivant : la valeur du bouton part bien avec le formulaire.
  window.setTimeout(() => { button.disabled = true; }, 0);
}

function resetBusy(button) {
  if (!button || !button.classList.contains("is-busy")) return;
  button.classList.remove("is-busy");
  button.removeAttribute("aria-busy");
  button.disabled = false;
  if (button.dataset.boIdle !== undefined) {
    button.innerHTML = button.dataset.boIdle;
    delete button.dataset.boIdle;
  } else {
    button.querySelector(".bo-spinner")?.remove();
  }
}

/** Fenêtre de confirmation (remplace window.confirm) ; renvoie une promesse booléenne. */
function askConfirmation(message, { danger = false, okLabel = "Confirmer" } = {}) {
  const dialog = document.getElementById("bo-confirm");
  // eslint-disable-next-line no-alert
  if (!dialog) return Promise.resolve(window.confirm(message));
  const text = dialog.querySelector("[data-bo-confirm-text]");
  const ok = dialog.querySelector("[data-bo-confirm-ok]");
  text.textContent = message;
  ok.textContent = okLabel;
  ok.classList.toggle("btn--danger", danger);
  ok.classList.toggle("btn--primary", !danger);
  return new Promise((resolve) => {
    let answer = false;
    const onOk = () => {
      answer = true;
      closeModal(dialog);
    };
    ok.addEventListener("click", onOk, { once: true });
    dialog.addEventListener("close", () => {
      ok.removeEventListener("click", onOk);
      resolve(answer);
    }, { once: true });
    openModal(dialog);
    ok.focus({ preventScroll: true });
  });
}

function confirmationFor(form, submitter) {
  const asked = submitter?.dataset.boConfirm || form.dataset.boConfirm;
  if (asked) return asked;
  // Les décisions « danger » (désactiver, masquer, refuser…) demandent toujours une confirmation.
  const danger = submitter?.matches(".bo-danger, .btn--danger") ? submitter : form.querySelector("button.bo-danger, button.btn--danger");
  if (!danger) return "";
  const label = danger.textContent.trim().replace(/\s+/g, " ");
  return `${label} : confirmer cette action ?`;
}

function initSubmissions() {
  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.closest(".bo-main")) return;
    if (form.hasAttribute("data-modal-form") || (form.method || "get").toLowerCase() === "get") return;
    const submitter = event.submitter || form.querySelector("button[type=submit], button:not([type])");
    if (form.dataset.boConfirmed !== "1") {
      const message = confirmationFor(form, submitter);
      if (message) {
        event.preventDefault();
        const danger = Boolean(submitter?.matches(".bo-danger, .btn--danger"));
        askConfirmation(message, { danger, okLabel: danger ? "Oui, confirmer" : "Confirmer" }).then((yes) => {
          if (!yes) return;
          form.dataset.boConfirmed = "1";
          form.requestSubmit(submitter || undefined);
        });
        return;
      }
    }
    delete form.dataset.boConfirmed;
    if (event.defaultPrevented) return;
    setBusy(submitter);
  });
  // Retour arrière du navigateur : les boutons redeviennent utilisables.
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) document.querySelectorAll(".bo-main .is-busy").forEach(resetBusy);
  });
}

/**
 * Aperçu des images avant enregistrement : un nouveau fichier s'affiche tout de suite,
 * et le choix « Couleur » / « Noir et blanc » s'applique à l'aperçu dès le clic.
 */
function initImagePreviews() {
  document.querySelectorAll("[data-bo-image]").forEach((root) => {
    const box = root.querySelector("[data-bo-preview-box]");
    const state = root.querySelector("[data-bo-preview-state]");
    const empty = root.querySelector("[data-bo-preview-empty]");
    const modeBadge = root.querySelector("[data-bo-mode-badge]");
    const radios = [...root.querySelectorAll('[data-bo-mode] input[type="radio"]')];
    const saveMode = root.querySelector("[data-bo-mode-save]");
    const stateText = state?.textContent || "";
    let objectUrl = "";

    const currentMode = () => radios.find((radio) => radio.checked)?.value || "color";
    const initialMode = currentMode();
    const preview = () => root.querySelector("[data-bo-preview]");

    const applyMode = () => {
      const mono = currentMode() === "mono";
      root.querySelectorAll("[data-bo-preview]").forEach((element) => element.classList.toggle(MONO, mono));
      radios.forEach((radio) => radio.closest(".bo-mode__option")?.classList.toggle("is-checked", radio.checked));
      if (modeBadge) modeBadge.textContent = mono ? "Noir et blanc" : "Couleur";
      const changed = currentMode() !== initialMode;
      box?.classList.toggle("is-pending", changed || Boolean(objectUrl));
      if (saveMode) saveMode.disabled = !changed;
      if (state && !objectUrl) state.textContent = changed ? "Aperçu · pas encore enregistré" : stateText;
    };

    radios.forEach((radio) => radio.addEventListener("change", applyMode));
    applyMode();

    // État avant le choix d'un fichier, pour « Annuler » (aucun envoi n'a eu lieu).
    const startPreview = preview();
    const startSrc = startPreview?.getAttribute("src") || "";
    const startMono = startPreview?.classList.contains(MONO) || false;
    const saveButtons = [...root.querySelectorAll("[data-bo-replace-save]")];
    const cancelButtons = [...root.querySelectorAll("[data-bo-replace-cancel]")];

    const cancelReplacement = () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      objectUrl = "";
      root.querySelectorAll('input[type="file"]').forEach((input) => { input.value = ""; });
      const element = preview();
      if (startPreview) {
        if (element !== startPreview) {
          element?.remove();
          box?.prepend(startPreview);
        }
        startPreview.hidden = false;
        startPreview.src = startSrc;
        startPreview.classList.toggle(MONO, startMono);
      } else {
        element?.remove();
        if (empty) empty.hidden = false;
        const placeholder = box?.querySelector(".bo-asset__placeholder");
        if (placeholder) placeholder.hidden = false;
      }
      if (state) {
        state.textContent = stateText;
        state.classList.remove("badge--booked");
      }
      saveButtons.forEach((button) => { button.disabled = true; });
      cancelButtons.forEach((button) => { button.hidden = true; });
      box?.classList.remove("is-pending");
      applyMode();
    };
    cancelButtons.forEach((button) => button.addEventListener("click", cancelReplacement));

    root.querySelectorAll('input[type="file"]').forEach((input) => {
      input.addEventListener("change", () => {
        const file = input.files?.[0];
        if (objectUrl) URL.revokeObjectURL(objectUrl);
        objectUrl = "";
        if (!file) {
          cancelReplacement();
          return;
        }
        if (!box) return;
        const isVideo = file.type.startsWith("video/");
        if (!isVideo && !file.type.startsWith("image/")) return;
        objectUrl = URL.createObjectURL(file);
        let element = preview();
        const wanted = isVideo ? "VIDEO" : "IMG";
        if (!element || element.tagName !== wanted) {
          element?.remove();
          const placeholder = box.querySelector(".bo-asset__placeholder");
          if (placeholder) placeholder.hidden = true;
          element = document.createElement(isVideo ? "video" : "img");
          element.dataset.boPreview = "";
          if (isVideo) Object.assign(element, { muted: true, loop: true, playsInline: true, controls: true });
          else element.alt = "Aperçu du nouveau fichier";
          box.prepend(element);
        }
        element.hidden = false;
        element.src = objectUrl;
        if (empty) empty.hidden = true;
        if (state) {
          state.textContent = "Nouveau fichier · aperçu";
          state.classList.add("badge--booked");
        }
        box.classList.add("is-pending", "is-flash");
        window.setTimeout(() => box.classList.remove("is-flash"), 600);
        saveButtons.forEach((button) => { button.disabled = false; });
        cancelButtons.forEach((button) => { button.hidden = false; });
        applyMode();
      });
    });
  });
}

/** Menu : la rubrique active reste visible, et un champ filtre les rubriques par leur nom. */
function initNavSearch() {
  const nav = document.querySelector("[data-bo-nav]");
  const input = document.querySelector("[data-bo-nav-search]");
  if (!nav) return;
  const active = nav.querySelector(".bo-nav__link.is-active");
  if (active && window.matchMedia("(min-width: 1025px)").matches) active.scrollIntoView({ block: "nearest" });
  if (!input) return;
  const normalize = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const groups = [...nav.querySelectorAll(".bo-nav__group")];
  const wasOpen = new Map(groups.map((group) => [group, group.open]));
  const empty = nav.querySelector("[data-bo-nav-empty]");
  input.addEventListener("input", () => {
    const words = normalize(input.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    nav.querySelectorAll(".bo-nav__list > li").forEach((item) => {
      const match = !words.length || words.every((word) => normalize(item.textContent).includes(word));
      item.hidden = !match;
      if (match) shown += 1;
    });
    groups.forEach((group) => {
      const visible = [...group.querySelectorAll("li")].some((item) => !item.hidden);
      group.hidden = Boolean(words.length) && !visible;
      group.open = words.length ? visible : wasOpen.get(group);
    });
    const heading = nav.querySelector("[data-bo-nav-heading]");
    const firstList = heading?.nextElementSibling;
    if (heading && firstList) heading.hidden = ![...firstList.children].some((item) => !item.hidden);
    if (empty) empty.hidden = shown > 0;
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      input.value = "";
      input.dispatchEvent(new Event("input"));
    }
    if (event.key === "Enter") {
      event.preventDefault();
      nav.querySelector(".bo-nav__list > li:not([hidden]) a")?.click();
    }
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
  initSubmissions();
  initImagePreviews();
  initNavSearch();
  initLive();
}
