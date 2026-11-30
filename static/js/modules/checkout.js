/**
 * Page de paiement : le champ « numéro Mobile Money » n'apparaît que pour
 * MTN et Orange ; une note s'affiche pour la carte (simulation).
 */

function update(form) {
  const checked = form.querySelector('input[name="method"]:checked');
  const method = checked ? checked.value : "";
  form.querySelectorAll("[data-for-method]").forEach((block) => {
    const visible = method !== "" && block.dataset.forMethod.split(/\s+/).includes(method);
    block.hidden = !visible;
    block.querySelectorAll("input").forEach((input) => {
      input.disabled = !visible;
    });
  });
}

export function initCheckout(root = document) {
  root.querySelectorAll("form[data-pay-form]").forEach((form) => {
    if (form.dataset.payReady) return;
    form.dataset.payReady = "true";
    form.addEventListener("change", (event) => {
      if (event.target.name === "method") update(form);
    });
    update(form);
  });
}
