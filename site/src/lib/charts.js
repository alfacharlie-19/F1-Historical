import * as Plot from "@observablehq/plot";
import { fmtPts } from "./format.js";

export function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function theme() {
  return {
    text: cssVar("--text"),
    text2: cssVar("--text-2"),
    text3: cssVar("--text-3"),
    grid: cssVar("--line"),
    muted: cssVar("--muted-series"),
    surface: cssVar("--surface"),
  };
}

/**
 * Highlighted competitors get their team colour; a second highlighted competitor in the
 * same colour is dashed so teammates stay distinguishable without relying on colour.
 */
export function styleHighlights(rows, highlightIds) {
  // Teammates share a colour, and historic liveries are often near-identical greens, so
  // any highlight close in colour to an earlier one gets a dash pattern as well.
  const DASHES = [null, "6,4", "2,3", "10,3,2,3", "1,4", "14,4"];
  const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const near = (a, b) => Math.hypot(...rgb(a).map((v, i) => v - rgb(b)[i])) < 70;
  const out = new Map();
  for (const id of highlightIds) {
    const r = rows.find((x) => x.id === id);
    if (!r) continue;
    const similar = [...out.values()].filter((s) => near(s.color, r.color)).length;
    out.set(id, { color: r.color, dash: DASHES[Math.min(similar, DASHES.length - 1)] });
  }
  return out;
}

/**
 * Vertical offsets (dy, in px) so end labels don't overlap: sort by value and push each
 * label at least `gap` px from the one above. yMax/plotH convert values to pixels.
 */
export function spreadLabels(ends, yMax, plotH, gap) {
  const px = (v) => plotH - (v / yMax) * plotH;
  const sorted = [...ends].sort((a, b) => b.value - a.value).map((d) => ({ ...d, y0: px(d.value) }));
  let prev = -Infinity;
  for (const d of sorted) {
    const y = Math.max(d.y0, prev + gap);
    d.labelY = d.value - ((y - d.y0) / plotH) * yMax;
    prev = y;
  }
  return sorted;
}

/** Room an axis title takes beside (y) or below (x) the tick labels. */
export const TITLE_ROOM = 20;

/** A centred axis title with no arrow; offset is the axis's margin, so it sits at the chart's edge. */
const titled = (label, margin) => ({ label, labelAnchor: "center", labelArrow: "none", labelOffset: margin - 6 });

/** Y-axis title, written vertically. marginLeft is the chart's left margin, title room included. */
export const yTitle = (label, marginLeft) => titled(label, marginLeft);

/** X-axis title under the ticks. marginBottom is the chart's bottom margin, title room included. */
export const xTitle = (label, marginBottom) => titled(label, marginBottom);

/**
 * Y-axis rule for every chart: plain number ticks plus a vertical title ("Points").
 * Returns the y scale options plus the left margin the widest tick and the title need.
 */
export function yAxis(max, title, { height = 300, integer = true, format = fmtPts } = {}) {
  const count = Math.max(2, Math.round(height / 50));
  const raw = Math.max(max, integer ? 1 : 1e-9) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const steps = [1, 2, 2.5, 5, 10].map((m) => m * mag).filter((s) => !integer || Number.isInteger(s));
  const step = Math.max(integer ? 1 : 0, steps.find((s) => s >= raw));
  const top = Math.max(step, Math.ceil(max / step - 1e-9) * step);
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => +(i * step).toFixed(6));
  const widest = Math.max(...ticks.map((d) => format(d).length));
  const marginLeft = Math.max(36, Math.ceil(widest * 7 + 12)) + TITLE_ROOM;
  return {
    y: { domain: [0, top], ticks, tickFormat: format, tickSize: 0, ...yTitle(title, marginLeft) },
    marginLeft,
    top,
  };
}

/**
 * Attach the numbers behind a chart. Chart.svelte shows them as a table behind a
 * "Show data" toggle, so values that otherwise only appear on hover are reachable by
 * keyboard and screen reader. columns: header strings; rows: arrays of cell strings.
 */
export function withTable(el, columns, rows) {
  el.dataTable = { columns, rows };
  return el;
}

/** One row per competitor, one column per round, for the points and position charts. */
function roundTable(el, rows, rounds, asOf, cell) {
  const shown = rounds.filter((r) => r <= asOf && r > 0);
  return withTable(el, ["", ...shown.map((r) => `R${r}`)],
    rows.map((r) => [r.name, ...shown.map((rd) => {
      const s = r.series.find((x) => x.round === rd);
      return s ? cell(s) : "–";
    })]));
}

/** Round ticks, thinned so labels don't collide on narrow charts. */
function roundTicks(rounds, plotWidth) {
  const step = Math.max(1, Math.ceil((rounds.length * 22) / Math.max(plotWidth, 1)));
  return rounds.filter((_, i) => i % step === 0);
}

const roundName = (races, r) => races.find((x) => x.round === r)?.name ?? `Round ${r}`;

function lineData(rows, asOf, key) {
  return rows.flatMap((r) =>
    r.series
      .filter((s) => s.round <= asOf && s[key] != null)
      .map((s) => ({ id: r.id, name: r.name, short: r.short, round: s.round, value: s[key], points: s.points, gross: s.gross, pos: s.pos })),
  );
}

/** Cumulative points by round. Counted points solid; gross points faint in dropped-score years. */
export function pointsChart({ rows, races, rounds, asOf, highlight, showGross, width }) {
  const t = theme();
  const hi = styleHighlights(rows, highlight);
  const all = lineData(rows, asOf, "points");
  const base = all.filter((d) => !hi.has(d.id));
  const top = all.filter((d) => hi.has(d.id));
  const gross = showGross ? lineData(rows.filter((r) => hi.has(r.id)), asOf, "gross") : [];
  const ends = rows
    .filter((r) => hi.has(r.id))
    .map((r) => top.filter((d) => d.id === r.id).at(-1))
    .filter(Boolean);

  const height = Math.max(280, Math.min(420, width * 0.5)) + TITLE_ROOM;
  const plotH = height - 50 - TITLE_ROOM;
  const ya = yAxis(Math.max(1, ...all.map((d) => d.value), ...gross.map((d) => d.value)), "Points", { height: plotH });
  const yMax = ya.top;

  const marks = [
    Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
    Plot.ruleY([0], { stroke: t.text3 }),
    Plot.lineY(base, { x: "round", y: "value", z: "id", stroke: t.muted, strokeWidth: 1 }),
  ];
  for (const [id, s] of hi) {
    if (showGross)
      marks.push(Plot.lineY(gross.filter((d) => d.id === id), { x: "round", y: "value", stroke: s.color, strokeOpacity: 0.3, strokeWidth: 2, strokeDasharray: s.dash }));
    marks.push(Plot.lineY(top.filter((d) => d.id === id), { x: "round", y: "value", stroke: s.color, strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", strokeDasharray: s.dash }));
  }
  // End labels pushed apart get a thin leader back to their line end, so they never float free.
  const labels = spreadLabels(ends, yMax, plotH, 15);
  const leaders = labels.filter((d) => Math.abs(d.labelY - d.value) / yMax * plotH > 3);
  marks.push(
    Plot.link(leaders, { x1: "round", y1: "value", x2: "round", y2: "labelY", dx: 7, stroke: t.text3, strokeWidth: 1 }),
    Plot.dot(ends, { x: "round", y: "value", fill: (d) => hi.get(d.id).color, r: 4, stroke: t.surface, strokeWidth: 2 }),
    Plot.text(labels, { x: "round", y: "labelY", text: (d) => `${d.short} ${fmtPts(d.value)}`, textAnchor: "start", dx: 11, fill: t.text, fontSize: 12, fontWeight: 600 }),
    Plot.tip(all, Plot.pointer({
      x: "round", y: "value",
      title: (d) => `${d.name}\n${roundName(races, d.round)} (R${d.round})\n${fmtPts(d.points)} pts${showGross && d.gross !== d.points ? ` (${fmtPts(d.gross)} gross)` : ""}, P${d.pos ?? "–"}`,
    })),
  );

  const svg = Plot.plot({
    width, height,
    marginLeft: ya.marginLeft, marginRight: 90, marginBottom: 30 + TITLE_ROOM, marginTop: 20,
    style: { color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
    x: { domain: [rounds[0], rounds.at(-1)], ticks: roundTicks(rounds, width - 90 - ya.marginLeft), tickFormat: (d) => d, tickSize: 0, tickPadding: 8, ...xTitle("Round", 30 + TITLE_ROOM) },
    y: ya.y,
    marks,
  });
  return roundTable(svg, rows, rounds, asOf, (s) => fmtPts(s.points));
}

/**
 * Championship position by round (bump chart) for the whole field. Every line ends in its
 * code; hovering a line draws it in its team colour and fades the rest.
 */
export function bumpChart({ rows, races, rounds, asOf, highlight, width }) {
  const t = theme();
  const hi = styleHighlights(rows, highlight);
  const shown = lineData(rows, asOf, "pos");
  const ids = [...new Set(shown.map((d) => d.id))];
  const maxPos = Math.max(1, ...shown.map((d) => d.value));
  const cls = new Map(ids.map((id, i) => [id, `f-${i}`]));
  const color = new Map(rows.map((r) => [r.id, r.color]));
  const ends = ids.map((id) => shown.filter((d) => d.id === id).at(-1));

  const rowH = maxPos > 30 ? 14 : 22;
  const posTicks = Array.from({ length: maxPos }, (_, i) => i + 1).filter((p) => maxPos <= 25 || p === 1 || p % 5 === 0);
  const marks = [Plot.gridY(posTicks, { stroke: t.grid, strokeOpacity: 1 })];
  // Plain lines first, highlighted ones on top.
  const order = [...ids.filter((id) => !hi.has(id)), ...ids.filter((id) => hi.has(id))];
  for (const id of order) {
    const ds = shown.filter((d) => d.id === id);
    const s = hi.get(id);
    const className = `focusable ${cls.get(id)}`;
    marks.push(Plot.lineY(ds, {
      x: "round", y: "value", curve: "bump-x", className, strokeLinecap: "round",
      stroke: s ? s.color : t.muted, strokeWidth: s ? 2 : 1.25, strokeDasharray: s?.dash,
    }));
    if (s) marks.push(Plot.dot(ds, { x: "round", y: "value", fill: s.color, r: 3.5, stroke: t.surface, strokeWidth: 1.5, className }));
  }
  for (const d of ends) {
    const on = hi.has(d.id);
    marks.push(Plot.text([d], {
      x: "round", y: "value", text: "short", textAnchor: "start", dx: 8, className: `focusable ${cls.get(d.id)}`,
      fill: on ? t.text : t.text3, fontSize: 12, fontWeight: on ? 600 : 400,
    }));
  }
  marks.push(Plot.tip(shown, Plot.pointer({
    x: "round", y: "value",
    title: (d) => `${d.name}\n${roundName(races, d.round)} (R${d.round})\nP${d.value}, ${fmtPts(d.points)} pts`,
  })));

  const svg = Plot.plot({
    width, height: Math.max(260, rowH * maxPos + 50) + TITLE_ROOM,
    marginLeft: 36 + TITLE_ROOM, marginRight: 60, marginBottom: 30 + TITLE_ROOM,
    style: { color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
    x: { domain: [rounds[0], rounds.at(-1)], ticks: roundTicks(rounds, width - 96 - TITLE_ROOM), tickFormat: (d) => d, tickSize: 0, tickPadding: 8, ...xTitle("Round", 30 + TITLE_ROOM) },
    y: { domain: [1, maxPos], reverse: true, ticks: posTicks, tickFormat: (d) => `P${d}`, tickSize: 0, ...yTitle("Position", 36 + TITLE_ROOM) },
    marks,
  });

  hoverFocus(svg, cls, color);
  return roundTable(svg, rows, rounds, asOf, (s) => (s.pos ? `P${s.pos}` : "–"));
}

/**
 * Hover focus for a chart whose marks carry `focusable <cls>` classes and a Plot.pointer tip
 * whose data have an `id`: the hovered competitor's marks come forward in their colour and
 * everything else fades.
 */
export function hoverFocus(svg, cls, color) {
  let focused = null;
  svg.addEventListener("input", () => {
    const id = svg.value?.id ?? null;
    if (id === focused) return;
    focused = id;
    svg.classList.toggle("focusing", id != null);
    for (const el of svg.querySelectorAll(".focus-on")) el.classList.remove("focus-on");
    if (id == null) return;
    for (const el of svg.querySelectorAll(`.${cls.get(id)}`)) {
      el.classList.add("focus-on");
      el.style.setProperty("--focus-color", color.get(id));
      if (el.parentNode === svg) svg.appendChild(el); // draw above the others
    }
    const tip = svg.querySelector(':scope > [aria-label="tip"]');
    if (tip) svg.appendChild(tip); // the tooltip stays on top
  });
}

/**
 * Scenario planner: cumulative points, solid up to the starting round and dashed for the
 * picked rounds. lines: [{ id, name, short, color, real: [{round, points}], plan: [...] }]
 */
export function scenarioChart({ lines, races, rounds, fromRound, width }) {
  const t = theme();
  const real = lines.flatMap((l) => l.real.map((d) => ({ ...d, id: l.id, name: l.name })));
  // Each plan line starts at its last real point so the dash continues the solid line.
  const plan = lines.flatMap((l) => {
    const start = l.real.at(-1) ?? { round: fromRound, points: 0 };
    return [start, ...l.plan].map((d) => ({ ...d, id: l.id, name: l.name }));
  });
  const ends = lines.map((l) => {
    const d = l.plan.at(-1) ?? l.real.at(-1);
    return d && { id: l.id, short: l.short, color: l.color, round: d.round, value: d.points };
  }).filter(Boolean);

  const height = Math.max(260, Math.min(380, width * 0.45)) + TITLE_ROOM;
  const plotH = height - 50 - TITLE_ROOM;
  const ya = yAxis(Math.max(1, ...real.map((d) => d.points), ...plan.map((d) => d.points)), "Points", { height: plotH });
  const yMax = ya.top;
  const color = new Map(lines.map((l) => [l.id, l.color]));
  const labels = spreadLabels(ends, yMax, plotH, 15);

  const marks = [
    Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
    Plot.ruleY([0], { stroke: t.text3 }),
  ];
  // Name the two halves directly, so solid vs dashed needs no key.
  if (fromRound > rounds[0]) marks.push(
    Plot.ruleX([fromRound], { stroke: t.text3, strokeDasharray: "2,3" }),
    Plot.text([fromRound], { x: (d) => d, text: () => "Real", frameAnchor: "top", textAnchor: "end", dx: -6, dy: -10, fill: t.text2, fontSize: 12 }),
    Plot.text([fromRound], { x: (d) => d, text: () => "Scenario", frameAnchor: "top", textAnchor: "start", dx: 6, dy: -10, fill: t.text2, fontSize: 12 }),
  );
  else marks.push(Plot.text(["Scenario"], { text: (d) => d, frameAnchor: "top-left", textAnchor: "start", dx: 4, dy: -10, fill: t.text2, fontSize: 12 }));
  for (const l of lines) {
    marks.push(
      Plot.lineY(real.filter((d) => d.id === l.id), { x: "round", y: "points", stroke: l.color, strokeWidth: 2, strokeLinejoin: "round" }),
      Plot.lineY(plan.filter((d) => d.id === l.id), { x: "round", y: "points", stroke: l.color, strokeWidth: 2, strokeDasharray: "5,4", strokeLinejoin: "round" }),
    );
  }
  marks.push(
    Plot.dot(ends, { x: "round", y: "value", fill: (d) => color.get(d.id), r: 4, stroke: t.surface, strokeWidth: 2 }),
    Plot.text(labels, { x: "round", y: "labelY", text: (d) => `${d.short} ${fmtPts(d.value)}`, textAnchor: "start", dx: 11, fill: t.text, fontSize: 12, fontWeight: 600 }),
    Plot.tip([...real, ...plan.filter((d) => d.round > fromRound)], Plot.pointer({
      x: "round", y: "points",
      title: (d) => `${d.name}\n${roundName(races, d.round)} (R${d.round})\n${fmtPts(d.points)} pts${d.round > fromRound ? " in this scenario" : ""}`,
    })),
  );

  return Plot.plot({
    width, height,
    marginLeft: ya.marginLeft, marginRight: 90, marginBottom: 30 + TITLE_ROOM, marginTop: 20,
    style: { color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
    x: { domain: [rounds[0], rounds.at(-1)], ticks: roundTicks(rounds, width - 90 - ya.marginLeft), tickFormat: (d) => (d === 0 ? "Start" : d), tickSize: 0, tickPadding: 8, ...xTitle("Round", 30 + TITLE_ROOM) },
    y: ya.y,
    marks,
  });
}
