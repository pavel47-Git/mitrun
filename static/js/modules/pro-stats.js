/**
 * Statistiques de l'espace pro (cahier des charges 11.2) : mise à jour toutes les
 * 10 s (suspendue quand l'onglet est caché), indicateurs, graphiques SVG dessinés
 * sans bibliothèque externe, calendrier d'activité et dernières transactions.
 * Les données initiales sont dans <script id="pro-stats-data" type="application/json">.
 */

import { splinePath } from "./charts.js";
import { fetchJSON } from "./http.js";

const REFRESH_MS = 10000;
const SVG = "http://www.w3.org/2000/svg";
const numberFormat = new Intl.NumberFormat("fr-FR");
// Même séparateur des milliers que le serveur : l'espace insécable (l'espace fine n'existe pas dans la police).
const number = { format: (value) => numberFormat.format(value).replace(/\u202f/g, "\u00a0") };
const shortDate = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short" });
const longDate = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });

function svgEl(name, attributes = {}, parent = null) {
  const element = document.createElementNS(SVG, name);
  Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, String(value)));
  if (parent) parent.append(element);
  return element;
}

function parseDay(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day);
}

function niceMax(value) {
  if (value <= 4) return 4;
  const magnitude = 10 ** Math.floor(Math.log10(value));
  return Math.ceil(value / magnitude) * magnitude;
}

function frame(container) {
  container.innerHTML = "";
  const width = Math.max(280, container.clientWidth);
  const height = container.clientHeight || 220;
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: "none" }, container);
  return { svg, width, height, left: 44, right: 8, top: 10, bottom: 24 };
}

function axes(chart, max, days, format = (v) => number.format(v)) {
  const { svg, width, height, left, right, top, bottom } = chart;
  const plotHeight = height - top - bottom;
  for (let step = 0; step <= 4; step += 1) {
    const value = (max / 4) * step;
    const y = top + plotHeight - (plotHeight * step) / 4;
    svgEl("line", { class: "chart__grid", x1: left, x2: width - right, y1: y, y2: y }, svg);
    const label = svgEl("text", { class: "chart__axis", x: left - 6, y: y + 3, "text-anchor": "end" }, svg);
    label.textContent = format(Math.round(value));
  }
  [0, Math.floor(days.length / 2), days.length - 1].forEach((index) => {
    const x = left + ((width - left - right) * (index + 0.5)) / days.length;
    const label = svgEl("text", { class: "chart__axis", x, y: height - 6, "text-anchor": "middle" }, svg);
    label.textContent = shortDate.format(parseDay(days[index]));
  });
}

export function barChart(container, days, values, unit = "XAF net") {
  const chart = frame(container);
  const max = niceMax(Math.max(...values, 0));
  axes(chart, max, days, (v) => (v >= 1000 ? `${Math.round(v / 1000)} k` : number.format(v)));
  const { svg, width, height, left, right, top, bottom } = chart;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const slot = plotWidth / days.length;
  // Barres en capsules : bâtons entièrement arrondis, largeur plafonnée.
  const barWidth = Math.max(3, Math.min(16, slot * 0.56));
  values.forEach((value, index) => {
    const barHeight = value ? Math.max(barWidth, (plotHeight * value) / max) : barWidth * 0.6;
    const rect = svgEl(
      "rect",
      {
        class: `chart__bar${value ? "" : " chart__bar--empty"}`,
        x: left + index * slot + (slot - barWidth) / 2,
        y: top + plotHeight - barHeight,
        width: barWidth,
        height: barHeight,
        rx: barWidth / 2,
      },
      svg,
    );
    const title = svgEl("title", {}, rect);
    title.textContent = `${longDate.format(parseDay(days[index]))} : ${number.format(value)} ${unit}`;
  });
}

export function lineChart(container, days, series) {
  const chart = frame(container);
  const max = niceMax(Math.max(...series.flatMap((item) => item.values), 0));
  axes(chart, max, days);
  const { svg, width, height, left, right, top, bottom } = chart;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const x = (index) => left + (plotWidth * (index + 0.5)) / days.length;
  const y = (value) => top + plotHeight - (plotHeight * value) / max;
  series.forEach(({ key, label, values }) => {
    // Courbe spline fluide (monotone : elle ne passe jamais sous zéro).
    const points = values.map((value, index) => [x(index), y(value)]);
    svgEl("path", { class: `chart__line chart__line--${key}`, d: splinePath(points) }, svg);
    values.forEach((value, index) => {
      if (!value) return;
      const dot = svgEl("circle", { class: `chart__dot chart__dot--${key}`, cx: x(index), cy: y(value), r: 3.5 }, svg);
      const title = svgEl("title", {}, dot);
      title.textContent = `${longDate.format(parseDay(days[index]))} : ${value} ${label}`;
    });
  });
}

function renderCalendar(container, cells) {
  container.innerHTML = "";
  const now = new Date();
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  cells.forEach((cell) => {
    const span = document.createElement("span");
    span.className = `heat heat--${cell.level}${cell.date === today ? " is-today" : ""}`;
    span.title = `${longDate.format(parseDay(cell.date))} : ${cell.count} action${cell.count > 1 ? "s" : ""}`;
    container.append(span);
  });
}

function renderTransactions(list, empty, items) {
  list.innerHTML = "";
  empty.hidden = items.length > 0;
  const template = list.dataset.receiptUrl;
  items.forEach((item) => {
    const row = document.createElement("li");
    if (item.refunded) row.classList.add("is-refunded");
    const label = document.createElement(item.receipt ? "a" : "span");
    label.className = "tx-list__label";
    label.textContent = item.label;
    if (item.receipt) label.href = template.replace("MIT-0000-000000", encodeURIComponent(item.receipt));
    const amount = document.createElement("span");
    amount.className = "tx-list__amount";
    amount.textContent = `${number.format(item.net)} XAF`;
    const meta = document.createElement("span");
    meta.className = "tx-list__meta";
    meta.textContent = `${item.date} · @${item.payer}${item.refunded ? " · remboursé" : ""}`;
    row.append(label, amount, meta);
    list.append(row);
  });
}

function renderKpis(root, kpis) {
  kpis.forEach((kpi) => {
    const item = root.querySelector(`[data-kpi="${kpi.key}"]`);
    if (!item) return;
    const value = item.querySelector("[data-kpi-value]");
    const text = typeof kpi.value === "number" ? number.format(kpi.value) : String(kpi.value);
    if (value.textContent !== text) {
      value.textContent = text;
      const holder = value.parentElement;
      holder.classList.remove("is-updated");
      void holder.offsetWidth;
      holder.classList.add("is-updated");
    }
    const delta = item.querySelector("[data-kpi-delta]");
    delta.classList.remove("is-up", "is-down");
    if (kpi.delta === null || kpi.delta === undefined) {
      delta.textContent = kpi.previous === 0 && kpi.value ? "nouveau" : "";
    } else {
      delta.textContent = `${kpi.delta >= 0 ? "+" : ""}${kpi.delta} %`;
      delta.classList.add(kpi.delta >= 0 ? "is-up" : "is-down");
    }
  });
}

function render(root, data) {
  renderKpis(root, data.kpis);
  const net = root.querySelector('[data-chart="net"]');
  if (net) barChart(net, data.series.days, data.series.net);
  const total = root.querySelector("[data-net-total]");
  if (total) total.textContent = `${number.format(data.series.net.reduce((sum, v) => sum + v, 0))} XAF`;
  const activity = root.querySelector('[data-chart="activity"]');
  if (activity) {
    lineChart(activity, data.series.days, [
      { key: "activity", label: "action(s)", values: data.series.activity },
      { key: "visits", label: "visite(s)", values: data.series.visits },
      { key: "followers", label: "abonné(s)", values: data.series.followers },
    ]);
  }
  const calendar = root.querySelector("[data-calendar]");
  if (calendar) renderCalendar(calendar, data.calendar);
  const list = root.querySelector("[data-transactions]");
  if (list) renderTransactions(list, root.querySelector("[data-transactions-empty]"), data.transactions);
  const stamp = root.querySelector("[data-updated-at]");
  if (stamp) stamp.textContent = data.updated_at;
}

export function initProStats() {
  const root = document.querySelector("[data-pro-stats]");
  if (!root) return;
  const initial = document.getElementById("pro-stats-data");
  let data = initial ? JSON.parse(initial.textContent) : null;
  let timer = 0;

  // Anneau de santé et barres : animation à l'arrivée.
  root.querySelectorAll("[data-score]").forEach((ring) => {
    window.requestAnimationFrame(() => {
      ring.style.strokeDasharray = `${ring.dataset.score} 100`;
    });
  });

  const refresh = async () => {
    window.clearTimeout(timer);
    if (!document.hidden) {
      const live = root.querySelector(".pro-head__live");
      live?.classList.add("is-refreshing");
      try {
        const { ok, data: fresh } = await fetchJSON(root.dataset.liveUrl);
        if (ok && fresh) {
          data = fresh;
          render(root, data);
        }
      } catch {
        /* nouvel essai au prochain tour */
      } finally {
        live?.classList.remove("is-refreshing");
      }
    }
    timer = window.setTimeout(refresh, REFRESH_MS);
  };

  if (data) render(root, data);
  let resizeTimer = 0;
  window.addEventListener("resize", () => {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(() => data && render(root, data), 200);
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
  timer = window.setTimeout(refresh, REFRESH_MS);
}
