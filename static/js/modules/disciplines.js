/**
 * Choix des disciplines d'un coach (formulaire « Devenir pro » et page « Mon profil coach ») :
 * - 5 disciplines au plus : une 6e case cochée est aussitôt décochée, avec un message ;
 * - chaque pastille cochée affiche son numéro dans l'ordre des clics (n° 1 = principale) ;
 * - cet ordre part au serveur dans un champ caché. Le serveur refait toutes les vérifications.
 */

function setupPicker(picker) {
  const max = Number(picker.dataset.max) || 5;
  const hidden = picker.querySelector("[data-discipline-order]");
  const counter = picker.querySelector("[data-discipline-count]");
  const boxes = [...picker.querySelectorAll('input[type="checkbox"]')];
  const checkedCodes = () => boxes.filter((box) => box.checked).map((box) => box.value);

  // Ordre de départ : celui envoyé par le serveur, puis les cases déjà cochées.
  let order = (hidden?.value || "").split(",").filter(Boolean);
  order = [...new Set([...order, ...checkedCodes()])].filter((code) => checkedCodes().includes(code));
  let warnTimer = 0;

  const render = (warning = "") => {
    boxes.forEach((box) => {
      const rank = box.closest("label")?.querySelector("[data-discipline-rank]");
      const index = order.indexOf(box.value);
      if (rank) rank.textContent = index >= 0 ? String(index + 1) : "";
    });
    if (hidden) hidden.value = order.join(",");
    picker.classList.toggle("is-full", order.length >= max);
    if (counter) {
      counter.textContent = warning || `${order.length} / ${max}`;
      counter.classList.toggle("is-warning", Boolean(warning));
    }
  };

  picker.addEventListener("change", (event) => {
    const box = event.target;
    if (!boxes.includes(box)) return;
    if (box.checked) {
      if (order.length >= max) {
        box.checked = false;
        render(`${max} disciplines au maximum`);
        window.clearTimeout(warnTimer);
        warnTimer = window.setTimeout(() => render(), 2200);
        return;
      }
      order.push(box.value);
    } else {
      order = order.filter((code) => code !== box.value);
    }
    render();
  });
  render();
}

export function initDisciplinePickers(root = document) {
  root.querySelectorAll("[data-discipline-picker]:not([data-picker-ready])").forEach((picker) => {
    picker.dataset.pickerReady = "1";
    setupPicker(picker);
  });
}
