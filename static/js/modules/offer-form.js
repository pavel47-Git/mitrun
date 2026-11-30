/**
 * Formulaire d'offre : les champs s'adaptent à l'activité et au type.
 * - coach : forfait de séances ou abonnement mensuel ;
 * - espace : abonnement mensuel ou package (espace obligatoire, coach facultatif).
 * Le serveur applique les mêmes règles.
 */

const KINDS = {
  coach: ["session_pack", "monthly"],
  facility_manager: ["monthly", "package"],
};

function update(form) {
  const activity = form.querySelector('[name="activity"]');
  const kind = form.querySelector('[name="kind"]');
  if (!activity || !kind) return;

  const allowed = KINDS[activity.value] || [];
  [...kind.options].forEach((option) => {
    option.disabled = option.value !== "" && allowed.length > 0 && !allowed.includes(option.value);
  });
  if (kind.selectedOptions[0] && kind.selectedOptions[0].disabled) {
    kind.value = allowed[0] || "";
    kind.dispatchEvent(new Event("change", { bubbles: true }));
  }

  form.querySelectorAll("[data-offer-for]").forEach((block) => {
    block.hidden = !block.dataset.offerFor.split(/\s+/).includes(activity.value);
  });
  form.querySelectorAll("[data-offer-kind]").forEach((block) => {
    block.hidden = !block.dataset.offerKind.split(/\s+/).includes(kind.value);
  });
}

export function initOfferForm(root = document) {
  root.querySelectorAll("form[data-offer-form]").forEach((form) => {
    if (form.dataset.offerReady) return;
    form.dataset.offerReady = "true";
    form.addEventListener("change", (event) => {
      if (event.target.name === "activity" || event.target.name === "kind") update(form);
    });
    update(form);
  });
}
