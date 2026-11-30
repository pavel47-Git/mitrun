/**
 * Champs mot de passe : bouton afficher / masquer, et jauge de solidité
 * pour les champs [data-password-meter]. La jauge est indicative : la
 * vraie validation est faite par le serveur.
 */

const EYE =
  '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>';
const EYE_OFF =
  '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3l18 18M10.6 5.1A10.6 10.6 0 0 1 12 5c6.4 0 10 7 10 7a17.6 17.6 0 0 1-3.2 4.2M6.6 6.6C3.9 8.4 2 12 2 12s3.6 7 10 7a9.7 9.7 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';

const LEVELS = [
  { label: "Trop court", tone: "danger" },
  { label: "Faible", tone: "danger" },
  { label: "Moyen", tone: "warning" },
  { label: "Solide", tone: "good" },
  { label: "Excellent", tone: "great" },
];

const COMMON = ["password", "motdepasse", "azerty", "qwerty", "123456", "mitrun", "cameroun", "football", "000000"];

export function passwordScore(value) {
  if (!value || value.length < 8) return 0;
  let score = 1;
  if (value.length >= 12) score += 1;
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score += 1;
  if (/\d/.test(value)) score += 0.5;
  if (/[^A-Za-z0-9]/.test(value)) score += 1;
  const lower = value.toLowerCase();
  if (COMMON.some((word) => lower.includes(word))) score -= 1.5;
  if (/^(.)\1+$/.test(value) || /^\d+$/.test(value)) score = 1;
  return Math.max(1, Math.min(4, Math.round(score)));
}

function addToggle(input) {
  if (input.dataset.toggleReady) return;
  input.dataset.toggleReady = "true";
  const wrapper = document.createElement("div");
  wrapper.className = "password-wrap";
  input.parentNode.insertBefore(wrapper, input);
  wrapper.appendChild(input);
  const button = document.createElement("button");
  button.type = "button";
  button.className = "password-toggle";
  button.setAttribute("aria-label", "Afficher le mot de passe");
  button.setAttribute("aria-pressed", "false");
  button.innerHTML = EYE;
  button.addEventListener("click", () => {
    const visible = input.type === "text";
    input.type = visible ? "password" : "text";
    button.innerHTML = visible ? EYE : EYE_OFF;
    button.setAttribute("aria-pressed", String(!visible));
    button.setAttribute("aria-label", visible ? "Afficher le mot de passe" : "Masquer le mot de passe");
    input.focus();
  });
  wrapper.appendChild(button);
}

function addMeter(input) {
  if (input.dataset.meterReady) return;
  input.dataset.meterReady = "true";
  const meter = document.createElement("div");
  meter.className = "pw-meter";
  meter.innerHTML =
    '<div class="pw-meter__bars" aria-hidden="true"><span></span><span></span><span></span><span></span></div><span class="pw-meter__label" aria-live="polite"></span>';
  const anchor = input.closest(".password-wrap") || input;
  anchor.insertAdjacentElement("afterend", meter);
  const label = meter.querySelector(".pw-meter__label");
  const update = () => {
    if (!input.value) {
      meter.dataset.level = "";
      label.textContent = "";
      return;
    }
    const score = passwordScore(input.value);
    meter.dataset.level = String(score);
    meter.dataset.tone = LEVELS[score].tone;
    label.textContent = `Solidité : ${LEVELS[score].label}`;
  };
  input.addEventListener("input", update);
  update();
}

export function initPasswords(root = document) {
  root.querySelectorAll('.field input[type="password"]').forEach((input) => {
    addToggle(input);
    if (input.hasAttribute("data-password-meter")) addMeter(input);
  });
}
