/**
 * Fenêtres (popups) basées sur <dialog>.
 *
 * - [data-modal-open="#id"]  ouvre une fenêtre présente dans la page ;
 * - [data-modal-url="/x/"]   charge un fragment HTML du serveur dans #modal-remote ;
 * - [data-modal-close]       ferme la fenêtre qui le contient ;
 * - form[data-modal-form]    est envoyé sans recharger la page : le serveur
 *   répond soit par du HTML (formulaire avec erreurs), soit par du JSON
 *   { redirect, message, level, reload }.
 * Le fragment chargé peut porter data-modal-size="split|wide|xl".
 */

import { isSameOrigin, request } from "./http.js";
import { toast } from "./toast.js";

const SIZES = ["split", "wide", "xl"];
let enhanceContent = () => {};
let lastTrigger = null;

function remoteDialog() {
  return document.getElementById("modal-remote");
}

function loadingMarkup() {
  return '<div class="modal__loading"><span class="spinner" role="status" aria-label="Chargement"></span></div>';
}

export function openModal(dialog) {
  if (!dialog || dialog.open) return;
  lastTrigger = document.activeElement;
  dialog.showModal();
  document.body.classList.add("is-locked");
  const focusTarget = dialog.querySelector("[autofocus], input:not([type=hidden]):not([tabindex='-1']), select, textarea, button");
  if (focusTarget) focusTarget.focus({ preventScroll: true });
}

export function closeModal(dialog) {
  if (!dialog || !dialog.open) return;
  dialog.close();
}

function onClosed(dialog) {
  if (!document.querySelector("dialog[open]")) document.body.classList.remove("is-locked");
  if (dialog.hasAttribute("data-modal-remote")) {
    const content = dialog.querySelector("[data-modal-content]");
    content.innerHTML = loadingMarkup();
    SIZES.forEach((size) => dialog.classList.remove(`modal--${size}`));
  }
  if (lastTrigger && typeof lastTrigger.focus === "function") lastTrigger.focus({ preventScroll: true });
}

function fillRemote(dialog, html) {
  const content = dialog.querySelector("[data-modal-content]");
  content.innerHTML = html;
  SIZES.forEach((size) => dialog.classList.remove(`modal--${size}`));
  const sized = content.querySelector("[data-modal-size]");
  if (sized && SIZES.includes(sized.dataset.modalSize)) {
    dialog.classList.add(`modal--${sized.dataset.modalSize}`);
  }
  const title = content.querySelector(".modal__title");
  if (title) {
    if (!title.id) title.id = "modal-remote-title";
    dialog.setAttribute("aria-labelledby", title.id);
  }
  enhanceContent(content);
}

export async function openRemote(url) {
  const dialog = remoteDialog();
  if (!dialog || !isSameOrigin(url)) {
    window.location.assign(url);
    return;
  }
  dialog.querySelector("[data-modal-content]").innerHTML = loadingMarkup();
  openModal(dialog);
  try {
    const response = await request(url);
    if (response.redirected && !isSameOrigin(response.url)) throw new Error("redirection externe");
    const contentType = response.headers.get("Content-Type") || "";
    if (contentType.includes("application/json")) {
      const data = await response.json();
      handleJSON(dialog, data);
      return;
    }
    if (!response.ok && response.status !== 400) throw new Error(`HTTP ${response.status}`);
    fillRemote(dialog, await response.text());
    const focusTarget = dialog.querySelector("[autofocus], input:not([type=hidden]):not([tabindex='-1'])");
    if (focusTarget) focusTarget.focus({ preventScroll: true });
  } catch {
    closeModal(dialog);
    window.location.assign(url);
  }
}

function handleJSON(dialog, data) {
  if (!data) return;
  if (data.login_url && isSameOrigin(data.login_url)) {
    openRemote(data.login_url);
    return;
  }
  if (data.message) toast(data.message, data.level || (data.ok === false ? "error" : "success"));
  if (data.error && !data.message) toast(data.error, "error");
  if (data.redirect && isSameOrigin(data.redirect)) {
    window.location.assign(data.redirect);
    return;
  }
  if (data.reload) {
    window.location.reload();
    return;
  }
  if (data.ok !== false) closeModal(dialog);
}

async function submitModalForm(form) {
  const dialog = form.closest("dialog");
  const submitter = form.querySelector('[type="submit"]');
  const action = form.getAttribute("action") || window.location.href;
  if (!isSameOrigin(action)) {
    form.submit();
    return;
  }
  if (submitter) submitter.classList.add("is-loading");
  try {
    const response = await request(action, {
      method: (form.getAttribute("method") || "POST").toUpperCase(),
      body: new FormData(form),
    });
    const contentType = response.headers.get("Content-Type") || "";
    if (contentType.includes("application/json")) {
      handleJSON(dialog, await response.json());
    } else if (dialog && dialog.hasAttribute("data-modal-remote")) {
      fillRemote(dialog, await response.text());
    } else {
      window.location.reload();
    }
  } catch {
    toast("Connexion impossible. Vérifiez votre réseau puis réessayez.", "error");
  } finally {
    if (submitter) submitter.classList.remove("is-loading");
  }
}

export function initModals({ onContent } = {}) {
  if (typeof onContent === "function") enhanceContent = onContent;

  document.addEventListener("click", (event) => {
    const remoteTrigger = event.target.closest("[data-modal-url]");
    if (remoteTrigger) {
      event.preventDefault();
      openRemote(remoteTrigger.dataset.modalUrl);
      return;
    }
    const opener = event.target.closest("[data-modal-open]");
    if (opener) {
      event.preventDefault();
      const dialog = document.querySelector(opener.dataset.modalOpen);
      if (dialog) {
        openModal(dialog);
        enhanceContent(dialog);
      }
      return;
    }
    const closer = event.target.closest("[data-modal-close]");
    if (closer) {
      closeModal(closer.closest("dialog"));
      return;
    }
    // Clic sur le fond (en dehors du panneau) : fermeture.
    if (event.target instanceof HTMLDialogElement && event.target.open) {
      const rect = event.target.getBoundingClientRect();
      const inside =
        event.clientX >= rect.left && event.clientX <= rect.right &&
        event.clientY >= rect.top && event.clientY <= rect.bottom;
      if (!inside) closeModal(event.target);
    }
  });

  document.addEventListener("submit", (event) => {
    const form = event.target.closest("form[data-modal-form]");
    if (!form) return;
    event.preventDefault();
    submitModalForm(form);
  });

  document.querySelectorAll("dialog").forEach((dialog) => {
    dialog.addEventListener("close", () => onClosed(dialog));
  });

  // Ouverture automatique d'une fenêtre demandée par l'adresse (?modal=/connexion/).
  const params = new URLSearchParams(window.location.search);
  const requested = params.get("modal");
  if (requested && requested.startsWith("/") && !requested.startsWith("//")) openRemote(requested);
}
