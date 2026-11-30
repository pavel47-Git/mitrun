/**
 * Messages « toast ». Les messages Django sont rendus côté serveur ;
 * Mitrun.toast(texte, niveau) en crée de nouveaux depuis le JavaScript.
 */

const ICONS = {
  success: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  error: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>',
  warning: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
};
const CLOSE_ICON = '<path d="M18 6 6 18M6 6l12 12"/>';
const LEVELS = new Set(["success", "error", "warning", "info"]);

function svg(paths) {
  return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
}

function dismiss(toast) {
  if (!toast || toast.classList.contains("is-leaving")) return;
  toast.classList.add("is-leaving");
  const remove = () => toast.remove();
  toast.addEventListener("animationend", remove, { once: true });
  window.setTimeout(remove, 400);
}

function schedule(toast) {
  const delay = toast.classList.contains("toast--error") ? 8000 : 5000;
  let timer = window.setTimeout(() => dismiss(toast), delay);
  toast.addEventListener("mouseenter", () => window.clearTimeout(timer));
  toast.addEventListener("mouseleave", () => {
    timer = window.setTimeout(() => dismiss(toast), 2000);
  });
}

export function toast(message, level = "info") {
  const stack = document.getElementById("toast-stack");
  if (!stack) return null;
  const safeLevel = LEVELS.has(level) ? level : "info";
  const element = document.createElement("div");
  element.className = `toast toast--${safeLevel}`;
  element.setAttribute("role", safeLevel === "error" ? "alert" : "status");
  element.dataset.toast = "";

  const icon = document.createElement("span");
  icon.className = "toast__icon";
  icon.innerHTML = svg(ICONS[safeLevel]);

  const text = document.createElement("p");
  text.className = "toast__text";
  text.textContent = message;

  const close = document.createElement("button");
  close.type = "button";
  close.className = "toast__close";
  close.dataset.toastClose = "";
  close.setAttribute("aria-label", "Fermer le message");
  close.innerHTML = svg(CLOSE_ICON);

  element.append(icon, text, close);
  stack.append(element);
  schedule(element);
  return element;
}

export function initToasts() {
  document.querySelectorAll("[data-toast]").forEach(schedule);
  document.addEventListener("click", (event) => {
    const close = event.target.closest("[data-toast-close]");
    if (close) {
      dismiss(close.closest("[data-toast]"));
      return;
    }
    const trigger = event.target.closest("[data-toast-message]");
    if (trigger) toast(trigger.dataset.toastMessage, trigger.dataset.toastLevel || "info");
  });
}
