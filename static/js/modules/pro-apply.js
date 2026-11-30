/**
 * Demande professionnelle : les champs s'adaptent à l'activité choisie
 * (pas de discipline pour un vendeur, nom de la boutique ou de la structure…).
 * Le serveur applique les mêmes règles.
 */

function update(form) {
  const checked = form.querySelector('input[name="activity"]:checked');
  const activity = checked ? checked.value : "";

  form.querySelectorAll("[data-for-activity]").forEach((section) => {
    const activities = section.dataset.forActivity.split(/\s+/);
    const visible = activity !== "" && activities.includes(activity);
    section.hidden = !visible;
    section.querySelectorAll("input, select, textarea").forEach((field) => {
      field.disabled = !visible;
    });
  });

  const hint = form.querySelector("[data-activity-hint]");
  if (hint) hint.hidden = activity !== "";

  const label = form.querySelector("[data-structure-label]");
  if (label && checked && checked.dataset.structureLabel) {
    const star = label.querySelector(".field__required");
    label.textContent = checked.dataset.structureLabel;
    if (star) label.appendChild(star);
  }
}

export function initProApply(root = document) {
  root.querySelectorAll("form[data-pro-form]").forEach((form) => {
    if (form.dataset.proReady) return;
    form.dataset.proReady = "true";
    form.addEventListener("change", (event) => {
      if (event.target.name === "activity") update(form);
    });
    update(form);
  });
}
