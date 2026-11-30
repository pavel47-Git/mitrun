/**
 * Formulaire de contact (pied de page, page Contact) : envoi sans recharger la
 * page, message de confirmation, erreurs affichées sous chaque champ.
 * Sans JavaScript, le formulaire s'envoie normalement.
 */

import { fetchJSON } from "./http.js";
import { toast } from "./toast.js";

function clearErrors(form) {
  form.querySelectorAll("[data-contact-error]").forEach((node) => node.remove());
  form.querySelectorAll(".field.has-error").forEach((field) => field.classList.remove("has-error"));
}

function showErrors(form, errors) {
  Object.entries(errors || {}).forEach(([name, messages]) => {
    const input = form.querySelector(`[name="${name}"]`);
    const field = input?.closest(".field");
    if (!field) return;
    field.classList.add("has-error");
    const list = document.createElement("ul");
    list.className = "field__errors";
    list.setAttribute("role", "alert");
    list.dataset.contactError = "";
    messages.forEach((message) => {
      const item = document.createElement("li");
      item.textContent = message;
      list.append(item);
    });
    field.append(list);
  });
}

export function initContact() {
  document.addEventListener("submit", async (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.matches("[data-contact-form]")) return;
    event.preventDefault();
    const button = form.querySelector('[type="submit"]');
    button.disabled = true;
    button.classList.add("is-loading");
    clearErrors(form);
    try {
      const { ok, data } = await fetchJSON(form.action, { method: "POST", body: new FormData(form) });
      if (ok && data && data.ok) {
        toast(data.message, "success");
        form.querySelector('textarea[name="message"]').value = "";
        const subject = form.querySelector('[name="subject"]');
        if (subject) subject.value = "";
      } else {
        showErrors(form, data && data.errors);
        toast((data && (data.error || data.message)) || "Envoi impossible pour le moment.", "error");
      }
    } catch {
      toast("Connexion impossible. Vérifie ton réseau.", "error");
    } finally {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
}
