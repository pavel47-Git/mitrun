/**
 * Interactions des membres :
 * - [data-requires-auth] : un visiteur qui tente l'action voit la fenêtre de
 *   connexion, puis revient sur la page ;
 * - form[data-follow] : abonnement en AJAX, compteur mis à jour, confettis ;
 * - [data-copy] : copie dans le presse-papiers.
 */

import { burst } from "./confetti.js";
import { fetchJSON } from "./http.js";
import { openRemote } from "./modal.js";
import { toast } from "./toast.js";

export function isMember() {
  return document.body.dataset.auth === "1";
}

export function openLogin(nextUrl = window.location.pathname + window.location.search) {
  const meta = document.querySelector('meta[name="mitrun-login-url"]');
  const base = (meta && meta.content) || "/connexion/";
  openRemote(`${base}?${new URLSearchParams({ next: nextUrl })}`);
}

function setFollowState(form, following) {
  const button = form.querySelector(".follow-btn");
  button.setAttribute("aria-pressed", String(following));
}

async function submitFollow(form) {
  const button = form.querySelector(".follow-btn");
  if (button.disabled) return;
  button.disabled = true;
  const wasFollowing = button.getAttribute("aria-pressed") === "true";
  setFollowState(form, !wasFollowing);
  try {
    const { ok, status, data } = await fetchJSON(form.action, { method: "POST", body: new FormData(form) });
    if (status === 401 && data && data.login_url) {
      setFollowState(form, wasFollowing);
      openRemote(data.login_url);
      return;
    }
    if (!ok || !data) {
      setFollowState(form, wasFollowing);
      toast((data && data.error) || "Action impossible pour le moment.", "error");
      return;
    }
    setFollowState(form, data.following);
    document.querySelectorAll("[data-followers-count]").forEach((counter) => {
      if (form.closest(".profile-head") || form.dataset.updatesCount !== undefined) {
        counter.textContent = new Intl.NumberFormat("fr-FR").format(data.followers);
      }
    });
    if (data.following) burst(button);
  } catch {
    setFollowState(form, wasFollowing);
    toast("Connexion impossible. Vérifiez votre réseau.", "error");
  } finally {
    button.disabled = false;
  }
}

async function copyText(text, message) {
  try {
    await navigator.clipboard.writeText(text);
    toast(message || "Copié.", "success");
  } catch {
    window.prompt("Copiez ce texte :", text);
  }
}

export function initMembers() {
  document.addEventListener(
    "click",
    (event) => {
      const guarded = event.target.closest("[data-requires-auth]");
      if (guarded && !isMember()) {
        event.preventDefault();
        event.stopPropagation();
        openLogin();
        return;
      }
      const copy = event.target.closest("[data-copy]");
      if (copy) copyText(copy.dataset.copy, copy.dataset.copyMessage);
      if (event.target.closest("[data-print]")) window.print();
    },
    true,
  );

  document.addEventListener("submit", (event) => {
    const form = event.target.closest("form[data-follow]");
    if (!form) return;
    event.preventDefault();
    if (!isMember()) {
      openLogin();
      return;
    }
    submitFollow(form);
  });
}
