/**
 * Bascule mode clair / sombre. Le choix est mémorisé un an dans un cookie
 * que le serveur lit pour appliquer le thème dès le chargement (aucun flash).
 */

const ONE_YEAR = 60 * 60 * 24 * 365;
const THEME_COLORS = { dark: "#050505", light: "#f4f5f0" };

function cookieName() {
  const meta = document.querySelector('meta[name="mitrun-theme-cookie"]');
  return (meta && meta.content) || "mitrun_theme";
}

export function currentTheme() {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

export function applyTheme(theme) {
  const next = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `${cookieName()}=${next}; Max-Age=${ONE_YEAR}; Path=/; SameSite=Lax${secure}`;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = THEME_COLORS[next];
  document.dispatchEvent(new CustomEvent("mitrun:theme", { detail: { theme: next } }));
}

export function initTheme() {
  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-theme-toggle]");
    if (!toggle) return;
    applyTheme(currentTheme() === "light" ? "dark" : "light");
  });
}
