// Comparison helpers and charts for the Head-to-head page.
import * as Plot from "@observablehq/plot";
import { cssVar, spreadLabels, yAxis, yTitle, xTitle, TITLE_ROOM } from "./charts.js";
import { fmtPts } from "./format.js";
import { started, yearTicks } from "./driver.js";

/** The two drivers' series colours, from the --pair-a / --pair-b tokens. */
export const pairColors = () => [cssVar("--pair-a"), cssVar("--pair-b")];

/**
 * One row per Grand Prix. In the 1950s a driver could hold more than one entry in a race
 * (shared cars); those merge into the best result, with points summed.
 */
export function raceRows(d) {
  const by = new Map();
  for (const r of d.races) {
    const k = `${r.y}-${r.r}`;
    const x = by.get(k);
    if (!x) { by.set(k, { ...r, key: k }); continue; }
    const better = r.f != null && (x.f == null || r.f < x.f);
    by.set(k, {
      ...(better ? r : x), key: k,
      p: (x.p ?? 0) + (r.p ?? 0),
      q: [x.q, r.q].filter((v) => v != null).sort((a, b) => a - b)[0] ?? null,
      pole: x.pole || r.pole, fl: x.fl || r.fl,
      s: started(x) || started(r) ? (better ? r.s : started(x) ? x.s : r.s) : x.s,
      m: [...x.m, ...r.m],
    });
  }
  return [...by.values()].sort((a, b) => a.y - b.y || a.r - b.r);
}

/** Career numbers for the comparison table. */
export function careerStats(d) {
  const c = d.career;
  const seasons = d.seasons;
  const best = Math.min(...seasons.map((s) => s.pos ?? Infinity));
  const ran = raceRows(d).filter(started);
  const fin = ran.filter((r) => r.f != null);
  const per = (n) => (c.starts ? n / c.starts : null);
  return {
    titles: c.titles,
    seasons: seasons.length,
    starts: c.starts,
    wins: c.wins, winRate: per(c.wins),
    poles: c.poles, poleRate: per(c.poles),
    podiums: c.podiums, podiumRate: per(c.podiums),
    fastest: c.fastest_laps,
    points: c.points, ppr: per(c.points),
    dnfs: c.dnfs, dnfRate: per(c.dnfs),
    bestPos: Number.isFinite(best) ? best : null,
    avgFinish: fin.length ? fin.reduce((s, r) => s + r.f, 0) / fin.length : null,
    first: seasons[0]?.season, last: seasons.at(-1)?.season,
  };
}

const pc = (v) => (v == null ? "–" : `${(v * 100).toFixed(v >= 0.1 || v === 0 ? 0 : 1)}%`);
const fx = (n) => (v) => (v == null ? "–" : v.toFixed(n));
const n0 = (v) => (v == null ? "–" : String(v));

/** Rows of the career comparison. `low` means lower is better. */
export const STAT_ROWS = [
  { key: "titles", label: "Championships", fmt: n0 },
  { key: "bestPos", label: "Best championship finish", fmt: (v) => (v ? `P${v}` : "–"), low: true, bar: false },
  { key: "seasons", label: "Seasons", fmt: n0, neutral: true },
  { key: "starts", label: "Starts", fmt: n0, neutral: true },
  { key: "wins", label: "Wins", fmt: n0 },
  { key: "winRate", label: "Win rate", fmt: pc },
  { key: "poles", label: "Poles", fmt: n0 },
  { key: "poleRate", label: "Pole rate", fmt: pc },
  { key: "podiums", label: "Podiums", fmt: n0 },
  { key: "podiumRate", label: "Podium rate", fmt: pc },
  { key: "fastest", label: "Fastest laps", fmt: n0 },
  { key: "points", label: "Points", fmt: fmtPts },
  { key: "ppr", label: "Points per start", fmt: fx(2) },
  { key: "avgFinish", label: "Average finish when classified", fmt: fx(1), low: true, bar: false },
  { key: "dnfRate", label: "Retirement rate", fmt: pc, low: true },
];

/** -1 if A leads, 1 if B leads, 0 for a tie or no contest. */
export function leader(row, a, b) {
  const x = a[row.key], y = b[row.key];
  if (row.neutral || x == null || y == null || x === y) return 0;
  return (x > y) !== !!row.low ? -1 : 1;
}

/**
 * Races both drivers entered, with both entries side by side. `both` marks races both started.
 */
export function sharedRaces(ra, rb) {
  const mb = new Map(rb.map((r) => [r.key, r]));
  return ra.filter((r) => mb.has(r.key)).map((a) => {
    const b = mb.get(a.key);
    return { key: a.key, y: a.y, r: a.r, name: a.name, cc: a.cc, a, b, both: started(a) && started(b) };
  });
}

/** Score the shared races: who qualified ahead, finished ahead (both classified), points. */
export function tally(rows) {
  const t = { races: 0, qa: 0, qb: 0, fa: 0, fb: 0, pa: 0, pb: 0, wa: 0, wb: 0, oa: 0, ob: 0 };
  for (const { a, b, both } of rows) {
    if (!both) continue;
    t.races++;
    if (a.q != null && b.q != null && a.q !== b.q) a.q < b.q ? t.qa++ : t.qb++;
    if (a.f != null && b.f != null) a.f < b.f ? t.fa++ : t.fb++;
    // Out-finished includes one driver classified while the other wasn't.
    if (a.f != null && (b.f == null || a.f < b.f)) t.oa++;
    else if (b.f != null && (a.f == null || b.f < a.f)) t.ob++;
    t.pa += a.p ?? 0; t.pb += b.p ?? 0;
    if (a.f === 1) t.wa++;
    if (b.f === 1) t.wb++;
  }
  return t;
}

export const ARC_STATS = [
  { key: "wins", label: "Wins", value: (r) => (r.f === 1 ? 1 : 0) },
  { key: "podiums", label: "Podiums", value: (r) => (r.f != null && r.f <= 3 ? 1 : 0) },
  { key: "poles", label: "Poles", value: (r) => (r.pole ? 1 : 0) },
  { key: "points", label: "Points", value: (r) => r.p ?? 0 },
];
export const ARC_AXES = [
  { key: "start", label: "Start number" },
  { key: "season", label: "Season" },
];

/** Running total of a stat, one point per start (or per season end). */
function arcSeries(rows, stat, axis, who) {
  let total = 0, n = 0;
  const out = [];
  for (const r of rows.filter(started)) {
    total += stat.value(r);
    n++;
    out.push({ who, n, y: r.y, name: r.name, value: total });
  }
  if (axis === "season") {
    const end = new Map();
    for (const d of out) end.set(d.y, d);
    return [...end.values()].map((d) => ({ ...d, x: d.y }));
  }
  return out.map((d) => ({ ...d, x: d.n }));
}

/** Two cumulative career lines on one chart, labelled at their ends. */
export function arcChart({ a, b, stat, axis, width }) {
  const t = {
    text: cssVar("--text"), text2: cssVar("--text-2"), text3: cssVar("--text-3"),
    grid: cssVar("--line"), surface: cssVar("--surface"),
  };
  const [ca, cb] = pairColors();
  const color = { a: ca, b: cb };
  const da = arcSeries(a.rows, stat, axis, "a");
  const db = arcSeries(b.rows, stat, axis, "b");
  const all = [...da, ...db];
  const xLabel = axis === "season" ? null : "Start number";
  const height = Math.max(260, Math.min(360, width * 0.45)) + (xLabel ? TITLE_ROOM : 0);
  const plotH = height - 56 - (xLabel ? TITLE_ROOM : 0);
  const ya = yAxis(Math.max(1, ...all.map((d) => d.value)), stat.label, { height: plotH });
  const yMax = ya.top;
  const name = { a: a.short, b: b.short };
  const ends = spreadLabels([da.at(-1), db.at(-1)].filter(Boolean), yMax, plotH, 15);
  const xs = all.map((d) => d.x);
  const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  const years = axis === "season" ? Array.from({ length: x1 - x0 + 1 }, (_, i) => x0 + i) : null;

  const line = (data, who) => Plot.lineY(data, {
    x: "x", y: "value", stroke: color[who], strokeWidth: 2.25, strokeLinejoin: "round", strokeLinecap: "round",
    strokeDasharray: who === "b" ? "6,3" : null, curve: axis === "start" ? "step-after" : "linear",
  });
  const marks = [
    Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
    Plot.ruleY([0], { stroke: t.text3 }),
    line(db, "b"),
    line(da, "a"),
    Plot.dot(ends, { x: "x", y: "value", r: 4, fill: (d) => color[d.who], stroke: t.surface, strokeWidth: 2 }),
    Plot.text(ends, {
      x: "x", y: "labelY", text: (d) => `${name[d.who]} ${fmtPts(d.value)}`,
      textAnchor: "start", dx: 9, fontSize: 12, fontWeight: 600, fill: t.text,
    }),
    Plot.tip(all, Plot.pointer({
      x: "x", y: "value",
      title: (d) => axis === "season"
        ? `${name[d.who]}, end of ${d.y}\n${fmtPts(d.value)} ${stat.label.toLowerCase()} after ${d.n} starts`
        : `${name[d.who]}, start ${d.n}\n${d.y} ${d.name}\n${fmtPts(d.value)} ${stat.label.toLowerCase()}`,
    })),
  ];
  return Plot.plot({
    width, height, marginLeft: ya.marginLeft, marginRight: 110, marginTop: 20, marginBottom: 32 + (xLabel ? TITLE_ROOM : 0),
    style: { color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
    x: axis === "season"
      ? { domain: [x0, x1], label: null, ticks: yearTicks(years, width - 154), tickFormat: "d", tickSize: 0, tickPadding: 8 }
      : { domain: [1, x1], tickSize: 0, tickPadding: 8, ticks: Math.min(x1, Math.floor(width / 60)), tickFormat: "d", ...xTitle(xLabel, 32 + TITLE_ROOM) },
    y: ya.y,
    marks,
  });
}

/**
 * Championship position by season for both drivers, P1 at the top. Seasons where only one
 * of them raced still show; a missing position (excluded or unclassified) leaves a gap.
 */
export function standingsChart({ a, b, width }) {
  const t = { text2: cssVar("--text-2"), text3: cssVar("--text-3"), grid: cssVar("--line"), surface: cssVar("--surface") };
  const [ca, cb] = pairColors();
  const rows = (d, who) => d.seasons.filter((s) => s.pos).map((s) => ({ who, y: s.season, pos: s.pos, champion: s.champion, pts: s.points }));
  const da = rows(a.d, "a"), db = rows(b.d, "b");
  const all = [...da, ...db];
  if (!all.length) return document.createElement("div");
  const y0 = Math.min(...all.map((d) => d.y)), y1 = Math.max(...all.map((d) => d.y));
  const years = Array.from({ length: y1 - y0 + 1 }, (_, i) => y0 + i);
  const maxPos = Math.min(30, Math.max(5, ...all.map((d) => d.pos)));
  const clip = (d) => ({ ...d, shown: Math.min(d.pos, maxPos) });
  const name = { a: a.short, b: b.short };
  const color = { a: ca, b: cb };
  // Break each line across career gaps.
  const seg = (data) => data.map((d, i) => ({ ...clip(d), seg: i && d.y - data[i - 1].y > 1 ? 1 : 0 })).map((d, i, arr) => ({ ...d, z: arr.slice(0, i + 1).reduce((s, x) => s + x.seg, 0) }));
  const sa = seg(da), sb = seg(db);
  const ticks = [1, 3, 5, 10, 15, 20, 25, 30].filter((p) => p <= maxPos);
  return Plot.plot({
    width, height: 240, marginLeft: 40 + TITLE_ROOM, marginRight: 12, marginTop: 14, marginBottom: 30,
    style: { color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
    x: { domain: [y0 - 0.5, y1 + 0.5], label: null, ticks: yearTicks(years, width - 52 - TITLE_ROOM), tickFormat: "d", tickSize: 0, tickPadding: 8 },
    y: { domain: [maxPos + 0.5, 0.5], ticks, tickFormat: (d) => `P${d}`, tickSize: 0, ...yTitle("Position", 40 + TITLE_ROOM) },
    marks: [
      Plot.gridY(ticks, { stroke: t.grid, strokeOpacity: 1 }),
      Plot.lineY(sb, { x: "y", y: "shown", z: "z", stroke: cb, strokeWidth: 1.75, strokeDasharray: "6,3" }),
      Plot.lineY(sa, { x: "y", y: "shown", z: "z", stroke: ca, strokeWidth: 1.75 }),
      Plot.dot([...sb, ...sa], {
        x: "y", y: "shown", r: (d) => (d.champion ? 5.5 : 3.5),
        fill: (d) => (d.champion ? color[d.who] : t.surface), stroke: (d) => color[d.who], strokeWidth: 1.75,
      }),
      Plot.tip(all.map(clip), Plot.pointer({
        x: "y", y: "shown",
        title: (d) => `${name[d.who]}, ${d.y}\nP${d.pos}${d.champion ? " (champion)" : ""}, ${fmtPts(d.pts)} pts`,
      })),
    ],
  });
}
