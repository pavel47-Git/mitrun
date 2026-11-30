/**
 * Widget de réservation : calendrier horizontal (jours déjà réservés en
 * orange), choix de l'heure (créneaux libres chargés depuis le serveur),
 * durée limitée aux heures libres consécutives, prix total calculé.
 * Le serveur revérifie tout (chevauchement, horaires, prix).
 */

import { fetchJSON } from "./http.js";

const formatter = new Intl.NumberFormat("fr-FR");

function setBars(root) {
  root.querySelectorAll("[data-width]").forEach((bar) => {
    bar.style.width = `${Math.max(0, Math.min(100, Number(bar.dataset.width) || 0))}%`;
  });
}

function setupWidget(widget) {
  if (widget.dataset.bookingReady) return;
  widget.dataset.bookingReady = "true";

  const url = widget.dataset.availabilityUrl;
  const price = Number(widget.dataset.hourlyPrice) || 0;
  const maxHours = Number(widget.dataset.maxHours) || 6;
  const dateInput = widget.querySelector("[data-booking-date]");
  const hourInput = widget.querySelector("[data-booking-hour]");
  const hoursBox = widget.querySelector("[data-hours]");
  const duration = widget.querySelector("[data-booking-duration]");
  const total = widget.querySelector("[data-booking-total]");
  const submit = widget.querySelector("[data-booking-submit]");
  let slots = [];

  const refresh = () => {
    const ready = dateInput.value && hourInput.value !== "";
    submit.disabled = !ready;
    total.textContent = ready ? `${formatter.format(price * Number(duration.value))} XAF` : "—";
  };

  const limitDuration = (startHour) => {
    // Durée maximale = heures libres consécutives à partir de l'heure choisie.
    let free = 0;
    for (const slot of slots) {
      if (slot.hour < startHour) continue;
      if (slot.status !== "free") break;
      free += 1;
    }
    const allowed = Math.max(1, Math.min(maxHours, free));
    [...duration.options].forEach((option) => {
      option.disabled = Number(option.value) > allowed;
    });
    if (Number(duration.value) > allowed) duration.value = String(allowed);
  };

  const renderHours = () => {
    hoursBox.innerHTML = "";
    const free = slots.filter((slot) => slot.status === "free");
    if (!free.length) {
      const empty = document.createElement("p");
      empty.className = "muted hours__hint";
      empty.textContent = "Plus aucun créneau libre ce jour-là.";
      hoursBox.append(empty);
      return;
    }
    slots.forEach((slot) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `hour hour--${slot.status}`;
      button.textContent = slot.label;
      button.disabled = slot.status !== "free";
      button.setAttribute("aria-pressed", "false");
      if (slot.status === "busy") button.setAttribute("aria-label", `${slot.label}, déjà réservé`);
      button.addEventListener("click", () => {
        hoursBox.querySelectorAll(".hour").forEach((other) => other.setAttribute("aria-pressed", "false"));
        button.setAttribute("aria-pressed", "true");
        hourInput.value = String(slot.hour);
        limitDuration(slot.hour);
        refresh();
      });
      hoursBox.append(button);
    });
  };

  const loadDay = async (iso) => {
    hourInput.value = "";
    hoursBox.innerHTML = '<p class="muted hours__hint">Chargement des créneaux…</p>';
    const { ok, data } = await fetchJSON(`${url}?date=${encodeURIComponent(iso)}`);
    if (!ok || !data || !data.ok) {
      hoursBox.innerHTML = '<p class="muted hours__hint">Impossible de charger les créneaux. Réessaie.</p>';
      return;
    }
    slots = data.slots;
    renderHours();
    refresh();
  };

  widget.querySelectorAll("[data-day]").forEach((day) => {
    day.addEventListener("click", () => {
      if (day.disabled) return;
      widget.querySelectorAll("[data-day]").forEach((other) => {
        other.classList.remove("is-selected");
        other.setAttribute("aria-selected", "false");
      });
      day.classList.add("is-selected");
      day.setAttribute("aria-selected", "true");
      dateInput.value = day.dataset.day;
      loadDay(day.dataset.day);
    });
  });

  // Navigation au clavier dans la bande de jours.
  const strip = widget.querySelector("[data-hcal]");
  strip.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    const days = [...strip.querySelectorAll("[data-day]:not([disabled])")];
    const index = days.indexOf(document.activeElement);
    const next = days[index + (event.key === "ArrowRight" ? 1 : -1)];
    if (next) {
      event.preventDefault();
      next.focus();
      next.scrollIntoView({ inline: "nearest", block: "nearest" });
    }
  });

  duration.addEventListener("change", refresh);
  refresh();
}

export function initBooking(root = document) {
  setBars(root);
  root.querySelectorAll("[data-booking]").forEach(setupWidget);
}
