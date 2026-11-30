/**
 * Graphiques SVG de MITRUN, sans bibliothèque :
 * - barres en capsules (bâtons entièrement arrondis) ;
 * - courbes spline fluides (spline cubique monotone : la courbe ne dépasse jamais
 *   les valeurs réelles, pas de faux creux sous zéro) avec aire en dégradé.
 * Les couleurs viennent des classes CSS (viz__*--lime, --amber, --violet).
 */

const SVG = "http://www.w3.org/2000/svg";
const numberFormat = new Intl.NumberFormat("fr-FR");
const shortDate = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short" });
const longDate = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });
let gradientId = 0;

export const formatNumber = (value) => numberFormat.format(value).replace(/ /g, " ");

export function svgEl(name, attributes = {}, parent = null) {
  const element = document.createElementNS(SVG, name);
  Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, String(value)));
  if (parent) parent.append(element);
  return element;
}

export function parseDay(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function niceMax(value) {
  if (value <= 4) return 4;
  const magnitude = 10 ** Math.floor(Math.log10(value));
  return Math.ceil(value / magnitude) * magnitude;
}

/** Chemin d'une spline cubique monotone (Fritsch-Carlson) passant par tous les points. */
export function splinePath(points) {
  const n = points.length;
  if (!n) return "";
  if (n === 1) return `M${points[0][0]},${points[0][1]}`;
  const dx = [];
  const slope = [];
  for (let i = 0; i < n - 1; i += 1) {
    dx[i] = points[i + 1][0] - points[i][0];
    slope[i] = dx[i] ? (points[i + 1][1] - points[i][1]) / dx[i] : 0;
  }
  const tangent = [slope[0]];
  for (let i = 1; i < n - 1; i += 1) {
    if (slope[i - 1] * slope[i] <= 0) {
      tangent[i] = 0;
    } else {
      const w1 = 2 * dx[i] + dx[i - 1];
      const w2 = dx[i] + 2 * dx[i - 1];
      tangent[i] = (w1 + w2) / (w1 / slope[i - 1] + w2 / slope[i]);
    }
  }
  tangent[n - 1] = slope[n - 2];
  let path = `M${points[0][0].toFixed(1)},${points[0][1].toFixed(1)}`;
  for (let i = 0; i < n - 1; i += 1) {
    const [x0, y0] = points[i];
    const [x1, y1] = points[i + 1];
    const third = dx[i] / 3;
    path += ` C${(x0 + third).toFixed(1)},${(y0 + tangent[i] * third).toFixed(1)} ${(x1 - third).toFixed(1)},${(y1 - tangent[i + 1] * third).toFixed(1)} ${x1.toFixed(1)},${y1.toFixed(1)}`;
  }
  return path;
}

function frame(container, { left = 40, bottom = 24 } = {}) {
  container.innerHTML = "";
  const width = Math.max(240, container.clientWidth);
  const height = container.clientHeight || 200;
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: "none" }, container);
  return { svg, width, height, left, right: 6, top: 12, bottom };
}

function grid(chart, max, format) {
  const { svg, width, height, left, right, top, bottom } = chart;
  const plotHeight = height - top - bottom;
  for (let step = 0; step <= 3; step += 1) {
    const y = top + plotHeight - (plotHeight * step) / 3;
    svgEl("line", { class: "viz__grid", x1: left, x2: width - right, y1: y, y2: y }, svg);
    if (left > 0) {
      const label = svgEl("text", { class: "viz__axis", x: left - 8, y: y + 3, "text-anchor": "end" }, svg);
      label.textContent = format(Math.round((max / 3) * step));
    }
  }
}

function dayLabels(chart, days) {
  const { svg, width, height, left, right } = chart;
  if (!days.length) return;
  const picks = [...new Set([0, Math.floor((days.length - 1) / 2), days.length - 1])];
  picks.forEach((index) => {
    const x = left + ((width - left - right) * (index + 0.5)) / days.length;
    const label = svgEl("text", { class: "viz__axis", x, y: height - 6, "text-anchor": "middle" }, svg);
    label.textContent = shortDate.format(parseDay(days[index]));
  });
}

export const compact = (v) => (v >= 1000000 ? `${Math.round(v / 100000) / 10} M` : v >= 1000 ? `${Math.round(v / 1000)} k` : formatNumber(v));

/** Motif hachuré (rayures à 45°) réutilisable dans un SVG ; renvoie son identifiant. */
function hatch(svg) {
  gradientId += 1;
  const id = `viz-hatch-${gradientId}`;
  const defs = svgEl("defs", {}, svg);
  const pattern = svgEl("pattern", { id, width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
  svgEl("rect", { class: "viz__hatch", x: 0, y: 0, width: 2.2, height: 6 }, pattern);
  return id;
}

/** Barres en capsules. options : { tone: "lime" | "amber" | "violet", unit, axis: true }. */
export function capsuleBars(container, days, values, { tone = "lime", unit = "", axis = true } = {}) {
  const chart = frame(container, { left: axis ? 40 : 0, bottom: axis ? 24 : 4 });
  const max = niceMax(Math.max(...values, 0));
  if (axis) {
    grid(chart, max, compact);
    dayLabels(chart, days);
  }
  const { svg, width, height, left, right, top, bottom } = chart;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const slot = plotWidth / Math.max(values.length, 1);
  const barWidth = Math.max(3, Math.min(18, slot * 0.56));
  const pattern = hatch(svg);
  values.forEach((value, index) => {
    const barHeight = value ? Math.max(barWidth, (plotHeight * value) / max) : barWidth * 0.6;
    const x = left + index * slot + (slot - barWidth) / 2;
    // Rail hachuré derrière chaque barre (la part « restante »), puis la capsule elle-même.
    svgEl("rect", { class: "viz__rail", x, y: top, width: barWidth, height: plotHeight, rx: barWidth / 2 }, svg);
    svgEl("rect", { x, y: top, width: barWidth, height: plotHeight, rx: barWidth / 2, fill: `url(#${pattern})` }, svg);
    const rect = svgEl(
      "rect",
      {
        class: `viz__bar viz__bar--${tone}${value ? "" : " viz__bar--empty"}`,
        x, y: top + plotHeight - barHeight, width: barWidth, height: barHeight, rx: barWidth / 2,
      },
      svg,
    );
    const title = svgEl("title", {}, rect);
    title.textContent = `${longDate.format(parseDay(days[index]))} : ${formatNumber(value)}${unit ? ` ${unit}` : ""}`;
  });
}

/** Courbes spline. series : [{ label, values, tone }]. La première série reçoit une aire en dégradé. */
export function splineChart(container, days, series, { unit = "", area = true, axis = true } = {}) {
  const chart = frame(container, { left: axis ? 40 : 0, bottom: axis ? 24 : 4 });
  const max = niceMax(Math.max(...series.flatMap((item) => item.values), 0));
  if (axis) {
    grid(chart, max, compact);
    dayLabels(chart, days);
  }
  const { svg, width, height, left, right, top, bottom } = chart;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const x = (index) => left + (plotWidth * (index + 0.5)) / days.length;
  const y = (value) => top + plotHeight - (plotHeight * value) / max;
  // Colonne mise en avant derrière le pic de la première série (comme une sélection).
  const first = series[0]?.values || [];
  const peakValue = Math.max(...first, 0);
  const peakIndex = peakValue > 0 ? first.indexOf(peakValue) : -1;
  if (peakIndex >= 0) {
    const bandWidth = Math.max(14, Math.min(44, (plotWidth / days.length) * 0.9));
    svgEl("rect", { class: "viz__band", x: x(peakIndex) - bandWidth / 2, y: top, width: bandWidth, height: plotHeight, rx: 10 }, svg);
  }
  series.forEach(({ label, values, tone = "lime" }, position) => {
    const points = values.map((value, index) => [x(index), y(value)]);
    const line = splinePath(points);
    if (area && position === 0 && points.length > 1) {
      gradientId += 1;
      const id = `viz-fade-${gradientId}`;
      const defs = svgEl("defs", {}, svg);
      const gradient = svgEl("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
      svgEl("stop", { offset: "0%", class: `viz__stop viz__stop--${tone}` }, gradient);
      svgEl("stop", { offset: "100%", class: `viz__stop viz__stop--${tone} viz__stop--end` }, gradient);
      const baseline = top + plotHeight;
      svgEl("path", {
        class: "viz__area",
        d: `${line} L${points[points.length - 1][0].toFixed(1)},${baseline} L${points[0][0].toFixed(1)},${baseline} Z`,
        fill: `url(#${id})`,
      }, svg);
    }
    svgEl("path", { class: `viz__line viz__line--${tone}`, d: line }, svg);
    // Point final mis en avant (dernière valeur connue).
    const last = points[points.length - 1];
    if (last) svgEl("circle", { class: `viz__dot viz__dot--${tone}`, cx: last[0], cy: last[1], r: 4.5 }, svg);
    values.forEach((value, index) => {
      if (!value) return;
      const hit = svgEl("circle", { class: "viz__hit", cx: points[index][0], cy: points[index][1], r: 8 }, svg);
      const title = svgEl("title", {}, hit);
      title.textContent = `${longDate.format(parseDay(days[index]))} : ${formatNumber(value)} ${label || unit}`.trim();
    });
    if (position === 0 && peakIndex >= 0) peakMarker(chart, points[peakIndex], compact(peakValue), tone);
  });
}

/** Bulle de valeur au-dessus du pic, avec un point cerclé (repère de lecture). */
function peakMarker(chart, [px, py], text, tone) {
  const { svg, width, left, right, top } = chart;
  svgEl("circle", { class: `viz__peak viz__peak--${tone}`, cx: px, cy: py, r: 6 }, svg);
  const pillWidth = text.length * 7 + 20;
  const pillHeight = 22;
  const pillX = Math.min(Math.max(px - pillWidth / 2, left), width - right - pillWidth);
  const pillY = Math.max(py - pillHeight - 12, top - 6);
  svgEl("rect", { class: `viz__pill viz__pill--${tone}`, x: pillX, y: pillY, width: pillWidth, height: pillHeight, rx: pillHeight / 2 }, svg);
  const label = svgEl("text", { class: "viz__pill-text", x: pillX + pillWidth / 2, y: pillY + 15, "text-anchor": "middle" }, svg);
  label.textContent = text;
}

/**
 * Anneau segmenté (répartition) avec un chiffre géant au centre.
 * spec : { segments: [{ label, value, tone }], center, caption }.
 */
export function donut(container, { segments = [], center = "", caption = "" } = {}) {
  container.innerHTML = "";
  const svg = svgEl("svg", { viewBox: "0 0 200 200", role: "presentation" }, container);
  const ring = { cx: 100, cy: 100, r: 78, pathLength: 100, transform: "rotate(-90 100 100)" };
  svgEl("circle", { ...ring, class: "viz__donut-track" }, svg);
  const total = segments.reduce((sum, item) => sum + (item.value || 0), 0);
  const visible = segments.filter((item) => item.value > 0);
  const gap = visible.length > 1 ? 7 : 0;
  let offset = 0;
  visible.forEach((item) => {
    const share = (item.value * 100) / total;
    const length = Math.max(0.5, share - gap);
    const arc = svgEl("circle", {
      ...ring,
      class: `viz__donut-arc viz__donut-arc--${item.tone}`,
      "stroke-dasharray": `${length} ${100 - length}`,
      "stroke-dashoffset": -(offset + gap / 2),
    }, svg);
    const title = svgEl("title", {}, arc);
    title.textContent = `${item.label} : ${Math.round(share)} %`;
    offset += share;
  });
  const value = svgEl("text", { class: "viz__donut-value", x: 100, y: caption ? 104 : 112, "text-anchor": "middle" }, svg);
  value.textContent = center;
  if (caption) {
    const sub = svgEl("text", { class: "viz__donut-caption", x: 100, y: 128, "text-anchor": "middle" }, svg);
    sub.textContent = caption;
  }
}

/** Rend tous les graphiques [data-viz] d'une page à partir d'un bloc JSON (id dans data-viz-source). */
export function renderVizIn(root, data) {
  root.querySelectorAll("[data-viz]").forEach((container) => {
    const spec = data[container.dataset.viz];
    if (!spec) return;
    if (spec.type === "bars") capsuleBars(container, spec.days, spec.values, spec);
    if (spec.type === "spline") splineChart(container, spec.days, spec.series, spec);
    if (spec.type === "donut") donut(container, spec);
  });
}

export function initViz() {
  document.querySelectorAll("[data-viz-source]").forEach((root) => {
    const source = document.getElementById(root.dataset.vizSource);
    if (!source) return;
    const data = JSON.parse(source.textContent);
    renderVizIn(root, data);
    let timer = 0;
    window.addEventListener("resize", () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => renderVizIn(root, data), 200);
    });
  });
}
