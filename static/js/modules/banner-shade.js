/**
 * Ombre intérieure des bannières ([data-banner-shade]) : l'intensité du dégradé du bas
 * s'adapte à la luminosité réelle de l'image. On lit le bas de l'image (là où se posent
 * les textes) sur un petit canevas : une image claire reçoit une ombre plus forte,
 * une image sombre une ombre plus légère. Résultat dans la variable CSS --shade (CSSOM,
 * compatible avec la politique de sécurité qui interdit les styles en ligne).
 */

const SAMPLE = 32;
const BOTTOM_SHARE = 0.45; // part basse de l'image analysée
const MIN_SHADE = 0.4;
const MAX_SHADE = 0.92;

/** Luminance de 0 (noir) à 1 (blanc) du bas de l'image : moyenne et zones les plus claires. */
export function bottomLuminance(image) {
  const canvas = document.createElement("canvas");
  canvas.width = SAMPLE;
  canvas.height = SAMPLE;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) return null;
  const height = image.naturalHeight * BOTTOM_SHARE;
  context.drawImage(image, 0, image.naturalHeight - height, image.naturalWidth, height, 0, 0, SAMPLE, SAMPLE);
  const { data } = context.getImageData(0, 0, SAMPLE, SAMPLE);
  const values = [];
  for (let index = 0; index < data.length; index += 4) {
    values.push((0.2126 * data[index] + 0.7152 * data[index + 1] + 0.0722 * data[index + 2]) / 255);
  }
  values.sort((a, b) => a - b);
  const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
  const highlights = values[Math.floor(values.length * 0.9)];
  // Les zones claires gênent le plus la lecture : elles pèsent davantage.
  return mean * 0.6 + highlights * 0.4;
}

export function shadeFor(luminance) {
  const value = MIN_SHADE + (MAX_SHADE - MIN_SHADE) * Math.min(1, Math.max(0, luminance) * 1.15);
  return Math.round(value * 100) / 100;
}

function apply(banner, image) {
  try {
    const luminance = bottomLuminance(image);
    if (luminance === null) return;
    banner.style.setProperty("--shade", String(shadeFor(luminance)));
    banner.dataset.bannerLuma = luminance.toFixed(2);
    banner.classList.add("is-shaded");
  } catch {
    // Image d'un autre domaine (canevas « protégé ») : l'ombre par défaut reste en place.
  }
}

export function initBannerShades(root = document) {
  root.querySelectorAll("[data-banner-shade]").forEach((banner) => {
    if (banner.classList.contains("is-shaded")) return;
    const image = banner.querySelector("img");
    if (!image) return;
    if (image.complete && image.naturalWidth) apply(banner, image);
    else image.addEventListener("load", () => apply(banner, image), { once: true });
  });
}
