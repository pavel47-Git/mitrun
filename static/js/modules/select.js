/**
 * Listes déroulantes stylisées. Amélioration progressive : le <select> natif
 * reste dans le formulaire (envoi, validation), une liste accessible
 * (rôle listbox, navigation au clavier) le pilote.
 * Toute liste .field select (simple) est améliorée, sauf [data-native].
 */

const CHEVRON =
  '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
const CHECK =
  '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>';

let uid = 0;
const openSelects = new Set();

function closeAll(except) {
  openSelects.forEach((api) => {
    if (api !== except) api.close();
  });
}

function enhanceSelect(select) {
  if (select.dataset.enhanced || select.multiple || select.hasAttribute("data-native")) return;
  select.dataset.enhanced = "true";
  uid += 1;
  const id = `select-${uid}`;

  const root = document.createElement("div");
  root.className = "select";
  select.parentNode.insertBefore(root, select);
  root.appendChild(select);
  select.classList.add("select__native");
  select.tabIndex = -1;
  select.setAttribute("aria-hidden", "true");

  const label = select.id ? document.querySelector(`label[for="${CSS.escape(select.id)}"]`) : null;
  if (label && !label.id) label.id = `${id}-label`;

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "select__trigger";
  trigger.id = `${id}-trigger`;
  trigger.setAttribute("aria-haspopup", "listbox");
  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-controls", `${id}-list`);
  if (label) trigger.setAttribute("aria-labelledby", `${label.id} ${trigger.id}`);
  if (select.disabled) trigger.disabled = true;

  const value = document.createElement("span");
  value.className = "select__value";
  const chevron = document.createElement("span");
  chevron.className = "select__chevron";
  chevron.innerHTML = CHEVRON;
  trigger.append(value, chevron);

  const list = document.createElement("ul");
  list.className = "select__list";
  list.id = `${id}-list`;
  list.setAttribute("role", "listbox");
  list.tabIndex = -1;
  list.hidden = true;
  if (label) list.setAttribute("aria-labelledby", label.id);

  root.append(trigger, list);

  let activeIndex = -1;

  const options = () => [...list.querySelectorAll('[role="option"]')];

  function build() {
    list.innerHTML = "";
    [...select.options].forEach((option, index) => {
      const item = document.createElement("li");
      item.className = "select__option";
      item.id = `${id}-opt-${index}`;
      item.setAttribute("role", "option");
      item.dataset.index = String(index);
      item.setAttribute("aria-selected", String(option.selected && option.value !== ""));
      if (option.disabled) item.setAttribute("aria-disabled", "true");
      const text = document.createElement("span");
      text.textContent = option.textContent;
      const tick = document.createElement("span");
      tick.innerHTML = option.selected && option.value !== "" ? CHECK : "";
      item.append(text, tick);
      list.append(item);
    });
  }

  function sync() {
    const selected = select.options[select.selectedIndex];
    const isPlaceholder = !selected || selected.value === "";
    value.textContent = selected ? selected.textContent : "";
    value.classList.toggle("is-placeholder", isPlaceholder);
    build();
  }

  function setActive(index) {
    const items = options();
    if (!items.length) return;
    activeIndex = Math.max(0, Math.min(index, items.length - 1));
    items.forEach((item, i) => item.classList.toggle("is-active", i === activeIndex));
    const active = items[activeIndex];
    list.setAttribute("aria-activedescendant", active.id);
    active.scrollIntoView({ block: "nearest" });
  }

  function choose(index) {
    const option = select.options[index];
    if (!option || option.disabled) return;
    select.selectedIndex = index;
    select.dispatchEvent(new Event("change", { bubbles: true }));
    api.close();
    trigger.focus();
  }

  const api = {
    open() {
      closeAll(api);
      list.hidden = false;
      root.classList.add("is-open");
      trigger.setAttribute("aria-expanded", "true");
      openSelects.add(api);
      setActive(select.selectedIndex >= 0 ? select.selectedIndex : 0);
      list.focus({ preventScroll: true });
    },
    close() {
      list.hidden = true;
      root.classList.remove("is-open");
      trigger.setAttribute("aria-expanded", "false");
      openSelects.delete(api);
    },
    isOpen() {
      return !list.hidden;
    },
  };

  trigger.addEventListener("click", () => (api.isOpen() ? api.close() : api.open()));
  trigger.addEventListener("keydown", (event) => {
    if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
      event.preventDefault();
      api.open();
    }
  });

  list.addEventListener("click", (event) => {
    const item = event.target.closest('[role="option"]');
    if (item) choose(Number(item.dataset.index));
  });
  list.addEventListener("mousemove", (event) => {
    const item = event.target.closest('[role="option"]');
    if (item) setActive(Number(item.dataset.index));
  });
  list.addEventListener("keydown", (event) => {
    const count = options().length;
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        setActive(activeIndex + 1);
        break;
      case "ArrowUp":
        event.preventDefault();
        setActive(activeIndex - 1);
        break;
      case "Home":
        event.preventDefault();
        setActive(0);
        break;
      case "End":
        event.preventDefault();
        setActive(count - 1);
        break;
      case "Enter":
      case " ":
        event.preventDefault();
        choose(activeIndex);
        break;
      case "Escape":
        event.preventDefault();
        event.stopPropagation();
        api.close();
        trigger.focus();
        break;
      case "Tab":
        api.close();
        break;
      default: {
        // Saut à la première option qui commence par la lettre tapée.
        if (event.key.length === 1) {
          const letter = event.key.toLowerCase();
          const items = options();
          const start = activeIndex + 1;
          for (let i = 0; i < items.length; i += 1) {
            const candidate = items[(start + i) % items.length];
            if (candidate.textContent.trim().toLowerCase().startsWith(letter)) {
              setActive(Number(candidate.dataset.index));
              break;
            }
          }
        }
      }
    }
  });

  if (label) label.addEventListener("click", (event) => {
    event.preventDefault();
    trigger.focus();
  });

  select.addEventListener("change", sync);
  if (select.form) select.form.addEventListener("reset", () => window.setTimeout(sync));
  sync();
}

export function initSelects(root = document) {
  root.querySelectorAll(".field select, select[data-select]").forEach(enhanceSelect);
}

document.addEventListener("click", (event) => {
  if (!event.target.closest(".select")) closeAll(null);
});
