// Aggregation and charts for the All-time page. Reuses the per-season rows in eras.json;
// with a team filter, drivers come from alltime.json's per-driver-per-team rows instead.
import * as Plot from "@observablehq/plot";
import { cssVar, spreadLabels, styleHighlights, withTable, yAxis, xTitle, TITLE_ROOM } from "./charts.js";

function theme() {
  return {
    text: cssVar("--text"), text2: cssVar("--text-2"), text3: cssVar("--text-3"),
    grid: cssVar("--line"), muted: cssVar("--muted-series"), surface: cssVar("--surface"),
  };
}
const style = (t) => ({ color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" });

/** Stats per kind. `rate` marks the ones that make sense per start. */
export const STATS = {
  driver: [
    { key: "w", label: "Wins", noun: "wins", rate: true, rateLabel: "Win Rate" },
    { key: "p", label: "Poles", noun: "poles", rate: true, rateLabel: "Pole Rate" },
    { key: "pd", label: "Podiums", noun: "podiums", rate: true, rateLabel: "Podium Rate" },
    { key: "ch", label: "Titles", noun: "titles", rate: false },
    { key: "fl", label: "Fastest laps", noun: "fastest laps", rate: true, rateLabel: "Fastest Lap Rate" },
    { key: "st", label: "Starts", noun: "starts", rate: false },
  ],
  constructor: [
    { key: "w", label: "Wins", noun: "wins", rate: true, rateLabel: "Win Rate" },
    { key: "p", label: "Poles", noun: "poles", rate: true, rateLabel: "Pole Rate" },
    { key: "pd", label: "Podiums", noun: "podium finishes", rate: true, rateKey: "pr", rateLabel: "Podium Rate" },
    { key: "one", label: "1-2s", noun: "one-two finishes", rate: true, rateLabel: "1-2 Rate" },
    { key: "ch", label: "Titles", noun: "titles", rate: false },
    { key: "st", label: "Races", noun: "races", rate: false },
  ],
};

const KEYS = ["st", "w", "p", "pd", "pr", "one", "fl", "ch"];

/**
 * Sum per-season rows (optionally only one team's) into one row per competitor, with the
 * per-season series kept for the career chart. `teamKey` picks the field naming the team.
 */
export function aggregate(rows, { from, to, team = null, teamKey = "team" }) {
  const m = new Map();
  for (const r of rows) {
    if (r.y < from || r.y > to) continue;
    if (team && (r.t ?? r.team) !== team) continue;
    let a = m.get(r.id);
    if (!a) {
      a = { id: r.id, seasons: new Map(), teams: new Map(), first: r.y, last: r.y };
      for (const k of KEYS) a[k] = 0;
      m.set(r.id, a);
    }
    for (const k of KEYS) a[k] += r[k] ?? 0;
    const s = a.seasons.get(r.y) ?? Object.fromEntries(KEYS.map((k) => [k, 0]));
    for (const k of KEYS) s[k] += r[k] ?? 0;
    a.seasons.set(r.y, s);
    a.first = Math.min(a.first, r.y);
    a.last = Math.max(a.last, r.y);
    const tk = r[teamKey] ?? r.t ?? r.id;
    const t = a.teams.get(tk) ?? { n: 0, color: r.c };
    t.n += r.st || 1;
    t.color = r.c ?? t.color;
    a.teams.set(tk, t);
  }
  return [...m.values()].map((a) => {
    const [teamId, t] = [...a.teams].sort((x, y) => y[1].n - x[1].n)[0] ?? [];
    const out = { ...a, team: teamId, color: t?.color ?? "#999999", nSeasons: a.seasons.size };
    for (const k of KEYS) out[`${k}_r`] = a.st ? a[k] / a.st : 0;
    return out;
  });
}

export const pct = (x, digits = 1) => `${(x * 100).toFixed(digits)}%`;

/**
 * Leaderboard as horizontal bars in each competitor's main team colour, value at the end.
 * Clicking a bar calls onpick(id).
 */
export function leaderChart({ rows, value: v, rate, names, width, onpick, describe }) {
  const t = theme();
  const data = rows.map((d, i) => ({ ...d, rank: i + 1, value: v(d), name: names(d.id) }));
  const narrow = width < 560;
  const longest = Math.max(...data.map((d) => d.name.length), 6);
  const marginLeft = Math.min(narrow ? 120 : 190, 26 + longest * 6.6);
  const max = Math.max(...data.map((d) => d.value), rate ? 0.01 : 1);
  const fmt = (x) => (rate ? pct(x) : String(x));
  const band = 26;
  const svg = Plot.plot({
    width, height: data.length * band + 8,
    marginLeft, marginRight: 52, marginTop: 4, marginBottom: 4,
    style: style(t),
    y: { type: "band", domain: data.map((d) => d.id), tickFormat: (id) => {
      const d = data.find((x) => x.id === id);
      const n = d.name;
      const room = Math.floor((marginLeft - 26) / 6.6);
      return `${d.rank}  ${n.length > room ? n.slice(0, room - 1) + "…" : n}`;
    }, label: null, tickSize: 0, tickPadding: 8, padding: 0.28 },
    x: { domain: [0, max], axis: null, nice: true },
    marks: [
      Plot.barX(data, { y: "id", x: "value", fill: "color", rx: 2 }),
      Plot.ruleX([0], { stroke: t.text3 }),
      Plot.text(data, { y: "id", x: "value", text: (d) => fmt(d.value), textAnchor: "start", dx: 6, fill: t.text, fontWeight: 600 }),
      Plot.tip(data, Plot.pointerY({ y: "id", x: "value", title: describe })),
    ],
  });
  svg.style.cursor = "pointer";
  svg.addEventListener("click", () => { if (svg.value) onpick?.(svg.value.id); });
  return svg;
}

/**
 * Running total of one stat by season of career (1 = first season in range), one line per
 * competitor, so careers of different lengths and decades line up from the same start.
 */
export function careerChart({ rows, key, unit, names, shortNames, width }) {
  const t = theme();
  const hi = styleHighlights(rows, rows.map((r) => r.id));
  const pts = [];
  for (const r of rows) {
    let n = 0, i = 0;
    pts.push({ id: r.id, i: 0, value: 0, year: null });
    for (const [y, s] of [...r.seasons].sort((a, b) => a[0] - b[0])) {
      i++;
      n += s[key];
      pts.push({ id: r.id, i, value: n, year: y, add: s[key], name: names(r.id) });
    }
  }
  const height = Math.max(280, Math.min(400, width * 0.5)) + TITLE_ROOM;
  const plotH = height - 50 - TITLE_ROOM;
  const ya = yAxis(Math.max(1, ...pts.map((d) => d.value)), unit[0].toUpperCase() + unit.slice(1), { height: plotH });
  const yMax = ya.top;
  const xMax = Math.max(...pts.map((d) => d.i));
  const ends = rows.map((r) => {
    const e = pts.filter((d) => d.id === r.id).at(-1);
    return { ...e, short: shortNames(r.id) };
  });
  const labels = spreadLabels(ends, yMax, plotH, 15);
  const leaders = labels.filter((d) => (Math.abs(d.labelY - d.value) / yMax) * plotH > 3);
  const marks = [
    Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
    Plot.ruleY([0], { stroke: t.text3 }),
  ];
  for (const r of [...rows].reverse()) {
    const s = hi.get(r.id);
    marks.push(Plot.line(pts.filter((d) => d.id === r.id), {
      x: "i", y: "value", stroke: s.color, strokeWidth: 2, strokeDasharray: s.dash,
      curve: "step-after", strokeLinejoin: "round",
    }));
  }
  marks.push(
    Plot.link(leaders, { x1: "i", y1: "value", x2: "i", y2: "labelY", dx: 7, stroke: t.text3, strokeWidth: 1 }),
    Plot.dot(ends, { x: "i", y: "value", fill: (d) => hi.get(d.id).color, r: 4, stroke: t.surface, strokeWidth: 2 }),
    Plot.text(labels, { x: "i", y: "labelY", text: (d) => `${d.short} ${d.value}`, textAnchor: "start", dx: 11, fill: t.text, fontSize: 12, fontWeight: 600 }),
    Plot.tip(pts.filter((d) => d.year), Plot.pointer({
      x: "i", y: "value",
      title: (d) => `${d.name}\n${d.year}, season ${d.i}\n${d.value} in total (+${d.add} that season)`,
    })),
  );
  const svg = Plot.plot({
    width, height, marginLeft: ya.marginLeft, marginRight: 120, marginTop: 20, marginBottom: 30 + TITLE_ROOM,
    style: style(t),
    x: { domain: [0, xMax], ...xTitle("Seasons raced", 30 + TITLE_ROOM), tickSize: 0, tickPadding: 8, ticks: Math.min(xMax, width < 560 ? 5 : 10), tickFormat: (d) => (Number.isInteger(d) ? d : "") },
    y: ya.y,
    marks,
  });
  return withTable(svg, ["", "Season", "Year", `Added`, "Running total"],
    pts.filter((d) => d.year).map((d) => [d.name, String(d.i), String(d.year), String(d.add), String(d.value)]));
}
