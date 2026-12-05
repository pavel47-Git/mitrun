/**
 * Textes et emojis posés sur une story : affichage commun à l'éditeur
 * (story-editor.js) et au lecteur (stories.js).
 *
 * Un élément : { type: "text" | "emoji", text, x, y, size, color, font, style }.
 * x et y (centre de l'élément) et size (taille de la police) sont relatifs à
 * l'écran 9:16 de la story (0 à 1) : la story garde la même mise en page sur
 * un téléphone ou un grand écran. Les valeurs sont recontrôlées par le serveur
 * (StoryForm.clean_overlays) ; le style passe par element.style (CSP).
 */

export const OVERLAY_COLORS = ["#ffffff", "#0a0d06", "#b8ff4f", "#ffd34d", "#ff7a45", "#5ee7ff", "#ff5fa2"];
export const OVERLAY_FONTS = [
  ["classique", "Classique"],
  ["titre", "TITRE"],
  ["etroit", "Étroit"],
  ["italique", "Italique"],
];
export const STORY_BACKGROUNDS = [
  ["vert", "Vert"],
  ["nuit", "Nuit"],
  ["coucher", "Coucher de soleil"],
  ["ocean", "Océan"],
];

const LIGHT_COLORS = new Set(["#ffffff", "#b8ff4f", "#ffd34d", "#5ee7ff"]);

/** Met à jour un nœud DOM pour qu'il représente l'élément « item ». */
export function paintOverlay(node, item) {
  const classes = ["story-ov", `story-ov--${item.type}`];
  if (item.type === "text") {
    classes.push(`story-ov--${item.font || "classique"}`, `story-ov--${item.style || "simple"}`);
    if (LIGHT_COLORS.has(item.color || "#ffffff")) classes.push("is-light");
    node.style.setProperty("--ov-color", item.color || "#ffffff");
  }
  node.className = classes.join(" ");
  node.textContent = item.text;
  node.style.left = `${(item.x ?? 0.5) * 100}%`;
  node.style.top = `${(item.y ?? 0.5) * 100}%`;
  node.style.setProperty("--ov-size", String(item.size || (item.type === "text" ? 0.08 : 0.16)));
  return node;
}

/** Affiche tous les éléments d'une story dans un calque (.story-layer). */
export function renderOverlays(layer, overlays = []) {
  const nodes = overlays.map((item) => {
    const node = paintOverlay(document.createElement("div"), item);
    node.setAttribute("aria-hidden", "true");
    return node;
  });
  layer.replaceChildren(...nodes);
}
