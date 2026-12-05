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

const CHAR_WIDTH = 6.1; // largeur moyenne d'un caractère des étiquettes (10 px, gras)
const GAP = 5;
const SUMMARY_WIDTH = 220;

/** Haut d'échelle « rond » et proche du maximum (4 graduations entières : 4, 8, 12, 20, 40…). */
function columnsMax(value) {
  if (value <= 4) return 4;
  const step = value / 4;
  const magnitude = 10 ** Math.floor(Math.log10(step));
  const nice = [1, 2, 3, 4, 5, 6, 8, 10].find((factor) => factor * magnitude >= step) * magnitude;
  return Math.ceil(nice) * 4;
}

/** Moyenne glissante centrée sur 3 périodes : la courbe de tendance qui ondule au-dessus des barres. */
function movingAverage(values) {
  return values.map((_, index) => {
    const window = values.slice(Math.max(0, index - 1), index + 2);
    return window.reduce((sum, value) => sum + value, 0) / window.length;
  });
}

/** Dégradé horizontal (bleu glacier vers la couleur de la série) pour la courbe de tendance. */
function trendGradient(svg, width, tone) {
  gradientId += 1;
  const id = `viz-trend-${gradientId}`;
  const defs = svgEl("defs", {}, svg);
  const gradient = svgEl("linearGradient", { id, gradientUnits: "userSpaceOnUse", x1: 0, y1: 0, x2: width, y2: 0 }, defs);
  svgEl("stop", { offset: "0%", class: "viz__trend-stop viz__trend-stop--start" }, gradient);
  svgEl("stop", { offset: "100%", class: `viz__trend-stop viz__trend-stop--${tone}` }, gradient);
  return id;
}

const ARROWS = {
  up: "M12 20V5M5 11.5 12 4.5l7 7",
  down: "M12 4v15M5 12.5l7 7 7-7",
  flat: "M4 12h16M14 6l6 6-6 6",
};

function arrowIcon(direction) {
  const svg = svgEl("svg", { class: "viz-sum__arrow", viewBox: "0 0 24 24", width: 30, height: 30, "aria-hidden": "true" });
  svgEl("path", { d: ARROWS[direction] }, svg);
  return svg;
}

function summaryTile(direction, title, caption, value, badge, unit = "") {
  const tile = document.createElement("div");
  tile.className = `viz-sum__tile is-${direction}`;
  tile.append(arrowIcon(direction));
  const text = document.createElement("p");
  text.className = "viz-sum__text";
  const strong = document.createElement("strong");
  strong.textContent = title;
  const small = document.createElement("span");
  small.textContent = caption;
  text.append(strong, small);
  const figure = document.createElement("p");
  figure.className = "viz-sum__value";
  figure.textContent = value;
  if (unit) {
    const small = document.createElement("small");
    small.textContent = ` ${unit}`;
    figure.append(small);
  }
  const pill = document.createElement("span");
  pill.className = "viz-sum__badge";
  pill.textContent = badge;
  tile.append(text, pill, figure);
  return tile;
}

/** Résumé à côté du graphique : période en cours (évolution vs la précédente) et total de la plage affichée. */
function summaryPanel(spec, item, labels, named = false) {
  const values = item.values;
  const count = values.length;
  const current = values[count - 1] || 0;
  const previous = values[count - 2] || 0;
  const total = values.reduce((sum, value) => sum + (value || 0), 0);
  const unit = spec.unit || "";
  let direction = "flat";
  let badge = "=";
  if (previous) {
    const delta = Math.round(((current - previous) * 100) / previous);
    direction = delta > 0 ? "up" : delta < 0 ? "down" : "flat";
    badge = `${delta > 0 ? "+" : ""}${delta} %`;
  } else if (current) {
    direction = "up";
    badge = "Nouveau";
  }
  const panel = document.createElement("aside");
  panel.className = "viz-sum";
  panel.setAttribute("aria-label", `Résumé : ${item.label}`);
  panel.append(
    summaryTile(direction, labels[count - 1], `${named ? `${item.label} · en cours` : "En cours"} · vs ${labels[count - 2] || "—"}`, formatNumber(current), badge, unit),
    summaryTile(
      "flat",
      "Total affiché",
      `${named ? `${item.label} · ` : ""}${labels[0]} → ${labels[count - 1]}`,
      formatNumber(total),
      `moy. ${compact(Math.round(total / Math.max(count, 1)))}`,
      unit,
    ),
  );
  return panel;
}

/** Coupe un libellé en lignes de `size` caractères au plus, sans couper les mots (null si un mot est trop long). */
function wrapLabel(label, size) {
  if (size < 4) return null;
  const lines = [];
  label.split(/\s+/).forEach((word) => {
    const last = lines[lines.length - 1];
    if (last !== undefined && `${last} ${word}`.length <= size) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  });
  return lines.every((line) => line.length <= size) ? lines : null;
}

/**
 * Graphique à colonnes (une ou plusieurs séries côte à côte), utilisé partout dans le back-office.
 * spec : { labels, titles, series: [{ label, values, tone }], unit, x_title, y_title, height, current }.
 * Style : panneau sombre, barres en pilules, courbe de tendance (moyenne sur 3 périodes),
 * période en cours entourée de pointillés, résumé (évolution, total) à côté.
 * - la période exacte est écrite sous chaque barre (« 01/12 », « Sem. 49 », « Déc. 2026 ») ;
 * - étiquettes sur plusieurs lignes ou inclinées quand la place manque, défilement au-delà : jamais tronquées ;
 * - axe des valeurs fixe à gauche, intitulés des deux axes ;
 * - valeur au survol, au clic (épinglée) et au clavier (Tab).
 */
export function columnChart(container, spec) {
  const labels = spec.labels || [];
  const titles = spec.titles || labels;
  const series = (spec.series || []).filter((item) => item && item.values);
  container.innerHTML = "";
  container.classList.add("viz--columns");
  const count = labels.length;
  if (!count || !series.length) {
    const empty = document.createElement("p");
    empty.className = "viz-columns__empty";
    empty.textContent = "Aucune donnée pour cette période.";
    container.append(empty);
    return;
  }
  const groups = series.length;
  const single = groups === 1;
  const current = Boolean(spec.current) && count > 1;
  const trend = single && current && count >= 4 && series[0].values.some((value) => value > 0);
  const trendValues = trend ? movingAverage(series[0].values.map((value) => value || 0)) : [];
  const max = columnsMax(Math.max(...series.flatMap((item) => item.values), ...trendValues, 0));
  const withSummary = current;
  const split = withSummary && container.clientWidth >= 800;
  container.classList.toggle("is-split", split);

  const stage = document.createElement("div");
  stage.className = "viz-columns__stage";
  container.append(stage);

  const axisWidth = spec.y_title ? 56 : 42;
  const top = 18;
  const plotHeight = spec.height || 200;
  const stageWidth = split ? container.clientWidth - SUMMARY_WIDTH - 14 : container.clientWidth;
  const stageBox = getComputedStyle(stage);
  const inset = ["paddingLeft", "paddingRight", "borderLeftWidth", "borderRightWidth"].reduce((sum, key) => sum + (parseFloat(stageBox[key]) || 0), 0);
  const visible = Math.max(180, stageWidth - inset - axisWidth);
  const longest = Math.max(...labels.map((label) => String(label).length), 1);
  const labelWidth = longest * CHAR_WIDTH + 10;
  const minBar = single ? 22 : groups * 12 + (groups - 1) * GAP;
  let slot = visible / count;
  // Peu de barres mais des libellés longs (catégories) : retour à la ligne (3 lignes au plus) plutôt qu'inclinaison.
  const wrapped = slot < labelWidth ? labels.map((label) => wrapLabel(String(label), Math.floor((slot - 8) / CHAR_WIDTH))) : null;
  const wrap = Boolean(wrapped && wrapped.every((lines) => lines && lines.length <= 3));
  const rotate = slot < labelWidth && !wrap;
  // Étiquettes inclinées : barres plus fines pour tout faire tenir sans défilement quand c'est possible.
  const minSlot = rotate ? Math.max(24, groups * 9 + 6) : Math.max(wrap ? 0 : labelWidth, minBar + 8);
  slot = Math.max(slot, minSlot);
  // Étiquettes inclinées : la première déborde à gauche de sa barre, on lui garde la place.
  const pad = rotate ? Math.max(0, Math.ceil(longest * CHAR_WIDTH * 0.72) - slot / 2 + 4) : 0;
  if (rotate) slot = Math.max(minSlot, (visible - pad) / count);
  const width = Math.max(visible, slot * count + pad + (current ? 4 : 0));
  const labelBand = rotate ? Math.ceil(longest * CHAR_WIDTH * 0.72) + 22 : wrap ? 12 * Math.max(...wrapped.map((lines) => lines.length)) + 18 : 28;
  const height = top + plotHeight + labelBand;
  const baseline = top + plotHeight;
  const y = (value) => baseline - (plotHeight * value) / max;

  const body = document.createElement("div");
  body.className = "viz-columns__body";
  stage.append(body);

  // Axe des valeurs : fixe, il reste visible pendant le défilement.
  const axis = svgEl("svg", { class: "viz-columns__axis", width: axisWidth, height, viewBox: `0 0 ${axisWidth} ${height}`, "aria-hidden": "true" }, body);
  for (let step = 0; step <= 4; step += 1) {
    const value = (max / 4) * step;
    const label = svgEl("text", { class: "viz__axis", x: axisWidth - 8, y: y(value) + 3, "text-anchor": "end" }, axis);
    label.textContent = compact(Math.round(value));
  }
  if (spec.y_title) {
    const title = svgEl("text", {
      class: "viz__axis-title", x: 10, y: top + plotHeight / 2, "text-anchor": "middle",
      transform: `rotate(-90 10 ${top + plotHeight / 2})`,
    }, axis);
    title.textContent = spec.y_title;
  }

  const scroller = document.createElement("div");
  scroller.className = "viz-columns__scroll";
  scroller.tabIndex = width > visible + 1 ? 0 : -1;
  if (width > visible + 1) scroller.setAttribute("aria-label", "Graphique défilant horizontalement");
  body.append(scroller);
  const svg = svgEl("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "presentation" }, scroller);

  for (let step = 1; step <= 4; step += 1) {
    const lineY = y((max / 4) * step);
    svgEl("line", { class: "viz__grid", x1: 0, x2: width, y1: lineY, y2: lineY }, svg);
  }

  const barWidth = single ? Math.max(10, Math.min(46, slot * 0.62)) : Math.max(8, Math.min(26, (slot * 0.8 - (groups - 1) * GAP) / groups));
  const groupWidth = barWidth * groups + GAP * (groups - 1);
  const tip = document.createElement("div");
  tip.className = "viz-tip";
  tip.hidden = true;
  tip.setAttribute("role", "status");
  let pinned = -1;
  const slots = [];
  const columns = [];
  const ticks = [];

  const unitFor = (item) => (spec.unit && !item.label.includes(spec.unit) ? ` ${spec.unit}` : "");
  const heading = (index) => `${titles[index] || labels[index]}${current && index === count - 1 ? " (en cours)" : ""}`;
  const describe = (index) => series.map((item) => `${item.label} : ${formatNumber(item.values[index] || 0)}${unitFor(item)}`).join(" · ");

  const show = (index) => {
    [slots, columns, ticks].forEach((list) => list.forEach((element, position) => element.classList.toggle("is-active", position === index)));
    tip.replaceChildren();
    const head = document.createElement("strong");
    head.textContent = heading(index);
    tip.append(head);
    series.forEach((item) => {
      const line = document.createElement("span");
      line.className = `viz-tip__row is-${item.tone || "lime"}`;
      line.textContent = `${item.label} : ${formatNumber(item.values[index] || 0)}${unitFor(item)}`;
      tip.append(line);
    });
    if (trend) {
      const line = document.createElement("span");
      line.className = "viz-tip__row is-trend";
      line.textContent = `Tendance (moyenne sur 3) : ${formatNumber(Math.round(trendValues[index] * 10) / 10)}`;
      tip.append(line);
    }
    tip.hidden = false;
    const box = container.getBoundingClientRect();
    const target = slots[index].getBoundingClientRect();
    const tipWidth = tip.offsetWidth;
    const left = Math.min(Math.max(target.left - box.left + target.width / 2 - tipWidth / 2, 0), box.width - tipWidth);
    tip.style.setProperty("left", `${left}px`);
    tip.style.setProperty("top", `${Math.max(target.top - box.top - tip.offsetHeight + 8, 0)}px`);
  };
  const hide = () => {
    if (pinned >= 0) return;
    tip.hidden = true;
    [slots, columns, ticks].forEach((list) => list.forEach((element) => element.classList.remove("is-active")));
  };

  labels.forEach((label, index) => {
    const slotX = pad + index * slot;
    const center = slotX + slot / 2;
    const startX = center - groupWidth / 2;
    const hit = svgEl("rect", {
      class: "viz__slot", x: center - Math.min(slot, groupWidth + 16) / 2, y: top - 10,
      width: Math.min(slot, groupWidth + 16), height: plotHeight + 14, rx: Math.min(slot, groupWidth + 16) / 2,
      tabindex: 0, role: "img", "aria-label": `${heading(index)} : ${describe(index)}`,
    }, svg);
    slots.push(hit);
    const column = svgEl("g", { class: "viz__column", "pointer-events": "none" }, svg);
    columns.push(column);
    // Période en cours (pas encore terminée) : pilule en pointillés sur toute la hauteur.
    if (current && index === count - 1) {
      const outline = groupWidth + 10;
      svgEl("rect", { class: "viz__current", x: center - outline / 2, y: top - 6, width: outline, height: plotHeight + 6, rx: outline / 2 }, column);
    }
    series.forEach((item, position) => {
      const value = item.values[index] || 0;
      const barX = startX + position * (barWidth + GAP);
      if (!value) {
        // Valeur nulle : simple point discret au pied de la colonne.
        svgEl("circle", { class: "viz__bar viz__bar--empty", cx: barX + barWidth / 2, cy: baseline - 4, r: 4 }, column);
        return;
      }
      const barHeight = Math.max(barWidth, baseline - y(value));
      svgEl("rect", {
        class: `viz__bar viz__bar--${item.tone || "lime"}${single ? " viz__bar--plain" : ""}`,
        x: barX, y: baseline - barHeight, width: barWidth, height: barHeight, rx: barWidth / 2,
      }, column);
    });
    const textX = center;
    const text = svgEl("text", {
      class: "viz__axis viz__axis--x", x: textX, y: baseline + (rotate ? 14 : 20),
      "text-anchor": rotate ? "end" : "middle",
      ...(rotate ? { transform: `rotate(-45 ${textX} ${baseline + 14})` } : {}),
    }, svg);
    ticks.push(text);
    if (wrap) {
      wrapped[index].forEach((line, row) => {
        const span = svgEl("tspan", { x: textX, dy: row ? 12 : 0 }, text);
        span.textContent = line;
      });
    } else {
      text.textContent = label;
    }
    hit.addEventListener("mouseenter", () => { if (pinned < 0) show(index); });
    hit.addEventListener("mouseleave", hide);
    hit.addEventListener("focus", () => show(index));
    hit.addEventListener("blur", () => { pinned = -1; hide(); });
    hit.addEventListener("click", (event) => {
      event.stopPropagation();
      pinned = pinned === index ? -1 : index;
      if (pinned >= 0) show(index); else hide();
    });
  });

  // Courbe de tendance par-dessus les barres (comme la courbe « année dernière » des maquettes).
  if (trend) {
    const tone = series[0].tone || "lime";
    const points = trendValues.map((value, index) => [pad + index * slot + slot / 2, y(value)]);
    svgEl("path", { class: "viz__trend", d: splinePath(points), stroke: `url(#${trendGradient(svg, width, tone)})`, "pointer-events": "none" }, svg);
  }

  if (spec.x_title) {
    const title = document.createElement("p");
    title.className = "viz-columns__x-title";
    title.textContent = spec.x_title;
    stage.append(title);
  }

  if (groups > 1 || trend || current || spec.legend) {
    const legend = document.createElement("ul");
    legend.className = "viz-columns__legend";
    legend.setAttribute("role", "list");
    series.forEach((item) => {
      const entry = document.createElement("li");
      entry.className = `is-${single ? "plain" : item.tone || "lime"}`;
      entry.textContent = item.label;
      legend.append(entry);
    });
    if (trend) {
      const entry = document.createElement("li");
      entry.className = "is-trend";
      entry.textContent = "Tendance (moyenne sur 3 périodes)";
      legend.append(entry);
    }
    if (current) {
      const entry = document.createElement("li");
      entry.className = "is-current";
      entry.textContent = "Période en cours";
      legend.append(entry);
    }
    stage.append(legend);
  }

  if (withSummary) container.append(summaryPanel(spec, series[0], labels, !single));
  container.append(tip);

  // Un clic ailleurs referme la bulle épinglée (un seul écouteur par graphique, même après un redessin).
  container.vizRelease?.();
  const release = () => { if (pinned >= 0) { pinned = -1; hide(); } };
  document.addEventListener("click", release);
  container.vizRelease = () => document.removeEventListener("click", release);

  // Les données les plus récentes (à droite) sont visibles d'emblée.
  if (width > visible + 1) scroller.scrollLeft = scroller.scrollWidth;
}

/**
 * Diagramme circulaire (anneau épais) avec légende interactive.
 * spec : { segments: [{ label, value, tone, url? }], unit, caption }.
 * Survol, clic ou clavier sur une part ou une ligne de légende : la part ressort,
 * les autres s'estompent et le centre affiche son pourcentage, son libellé et sa valeur.
 */
export function pieChart(container, spec) {
  const segments = (spec.segments || []).map((item) => ({ ...item, value: Number(item.value) || 0 }));
  const total = segments.reduce((sum, item) => sum + item.value, 0);
  const unit = spec.unit ? ` ${spec.unit}` : "";
  const share = (value) => (total ? (value * 100) / total : 0);
  const percent = (value) => {
    const raw = share(value);
    return `${raw > 0 && raw < 1 ? "< 1" : formatNumber(Math.round(raw))} %`;
  };
  container.innerHTML = "";
  container.classList.add("viz--pie");

  const layout = document.createElement("div");
  layout.className = "viz-pie";
  container.append(layout);

  const figure = document.createElement("div");
  figure.className = "viz-pie__figure";
  layout.append(figure);
  const svg = svgEl("svg", { viewBox: "0 0 240 240", role: "img", "aria-label": `${spec.caption || ""} : ${segments.map((item) => `${item.label} ${percent(item.value)}`).join(", ")}` }, figure);
  const ring = { cx: 120, cy: 120, r: 88, pathLength: 100, transform: "rotate(-90 120 120)" };
  svgEl("circle", { ...ring, class: "viz-pie__track" }, svg);
  svgEl("circle", { cx: 120, cy: 120, r: 58, class: "viz-pie__inner" }, svg);

  const visible = segments.filter((item) => item.value > 0);
  const gap = visible.length > 1 ? 1.4 : 0;
  let offset = 0;
  const arcs = new Map();
  visible.forEach((item) => {
    const part = share(item.value);
    const length = Math.max(0.4, part - gap);
    const arc = svgEl("circle", {
      ...ring,
      class: `viz-pie__arc viz-pie__arc--${item.tone || "lime"}`,
      "stroke-dasharray": `${length} ${100 - length}`,
      "stroke-dashoffset": -(offset + gap / 2),
    }, svg);
    arcs.set(item, arc);
    offset += part;
  });

  const value = svgEl("text", { class: "viz-pie__value", x: 120, y: 120, "text-anchor": "middle" }, svg);
  const caption = svgEl("text", { class: "viz-pie__caption", x: 120, y: 142, "text-anchor": "middle" }, svg);
  const detail = svgEl("text", { class: "viz-pie__detail", x: 120, y: 160, "text-anchor": "middle" }, svg);
  const rest = () => {
    // Total lisible au centre : exact jusqu'à 9 999, puis arrondi au dixième (« 270,5 k »).
    value.textContent = total >= 1000000 ? `${formatNumber(Math.round(total / 100000) / 10)} M` : total >= 10000 ? `${formatNumber(Math.round(total / 100) / 10)} k` : formatNumber(total);
    caption.textContent = spec.caption || "Total";
    detail.textContent = `${segments.length} catégories`;
  };
  rest();

  const legend = document.createElement("ul");
  legend.className = "viz-pie__legend";
  legend.setAttribute("role", "list");
  layout.append(legend);
  const rows = new Map();
  let pinned = null;

  const focus = (item) => {
    container.classList.toggle("has-focus", Boolean(item));
    arcs.forEach((arc, owner) => arc.classList.toggle("is-active", owner === item));
    rows.forEach((row, owner) => row.classList.toggle("is-active", owner === item));
    if (!item) { rest(); return; }
    value.textContent = percent(item.value);
    caption.textContent = item.label;
    detail.textContent = `${formatNumber(item.value)}${unit}`;
  };
  const enter = (item) => { if (!pinned) focus(item); };
  const leave = () => { if (!pinned) focus(null); };
  const toggle = (item) => { pinned = pinned === item ? null : item; focus(pinned); };

  segments.forEach((item) => {
    const row = document.createElement("li");
    row.className = `viz-pie__row is-${item.tone || "lime"}${item.value ? "" : " is-empty"}`;
    const link = document.createElement(item.url ? "a" : "button");
    link.className = "viz-pie__item";
    if (item.url) link.href = item.url; else link.type = "button";
    link.setAttribute("aria-label", `${item.label} : ${formatNumber(item.value)}${unit}, ${percent(item.value)}`);
    const name = document.createElement("span");
    name.className = "viz-pie__label";
    name.textContent = item.label;
    const amount = document.createElement("strong");
    amount.textContent = formatNumber(item.value);
    const part = document.createElement("span");
    part.className = "viz-pie__share";
    part.textContent = percent(item.value);
    link.append(name, amount, part);
    row.append(link);
    legend.append(row);
    rows.set(item, row);
    [link, arcs.get(item)].filter(Boolean).forEach((element) => {
      element.addEventListener("mouseenter", () => enter(item));
      element.addEventListener("mouseleave", leave);
    });
    link.addEventListener("focus", () => focus(item));
    link.addEventListener("blur", () => { pinned = null; focus(null); });
    arcs.get(item)?.addEventListener("click", (event) => { event.stopPropagation(); toggle(item); });
  });

  container.vizRelease?.();
  const release = () => { if (pinned) { pinned = null; focus(null); } };
  document.addEventListener("click", release);
  container.vizRelease = () => document.removeEventListener("click", release);
}

/** Rend tous les graphiques [data-viz] d'une page à partir d'un bloc JSON (id dans data-viz-source). */
export function renderVizIn(root, data) {
  root.querySelectorAll("[data-viz]").forEach((container) => {
    const spec = data[container.dataset.viz];
    if (!spec) return;
    if (spec.type === "bars") capsuleBars(container, spec.days, spec.values, spec);
    if (spec.type === "spline") splineChart(container, spec.days, spec.series, spec);
    if (spec.type === "donut") donut(container, spec);
    if (spec.type === "columns") columnChart(container, spec);
    if (spec.type === "pie") pieChart(container, spec);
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
