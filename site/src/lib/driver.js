// Charts and helpers for the Drivers page.
import * as Plot from "@observablehq/plot";
import { cssVar, yAxis, yTitle, xTitle, TITLE_ROOM } from "./charts.js";
import { fmtPts } from "./format.js";

const OUT_NAME = { Ret: "Retired", NC: "Not classified", DSQ: "Disqualified" };
const NO_START = new Set(["DNQ", "DNP", "DNS"]);
export const started = (r) => !NO_START.has(r.s);

function theme() {
  return {
    text: cssVar("--text"), text2: cssVar("--text-2"), text3: cssVar("--text-3"),
    grid: cssVar("--line"), muted: cssVar("--muted-series"), surface: cssVar("--surface"),
    good: cssVar("--good"), bad: cssVar("--bad"),
  };
}
const style = (t) => ({ color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" });

/** Mix two #rrggbb colours; t = share of b. */
export function mix(a, b, t) {
  const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [x, y] = [p(a), p(b)];
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("");
}

/** Year ticks thinned so labels never collide. */
export function yearTicks(years, plotWidth) {
  const per = plotWidth / Math.max(1, years.length);
  const step = per >= 34 ? 1 : per >= 16 ? 2 : per >= 7 ? 5 : 10;
  return years.filter((y) => y % step === 0 || years.length === 1);
}

/**
 * Points per season as bars in the main team's colour, championship position above each bar.
 * Gap years in a career stay as empty slots. Clicking a bar calls onpick(season).
 */
export function seasonsChart({ rows, selected, width, onpick }) {
  const t = theme();
  const first = rows[0].season, last = rows.at(-1).season;
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const per = (width - 54) / years.length;
  const height = 250;
  const ya = yAxis(Math.max(1, ...rows.map((d) => d.points)), "Points", { height: height - 50 });
  const fade = (d) => (selected && d.season !== selected ? 0.3 : 1);

  const marks = [
    Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
    Plot.barY(rows, {
      x: "season", y: "points", fill: (d) => d.team.color, fillOpacity: fade,
      insetLeft: per > 12 ? 2 : 0.5, insetRight: per > 12 ? 2 : 0.5,
    }),
    Plot.ruleY([0], { stroke: t.text3 }),
  ];
  if (per >= 20)
    marks.push(Plot.text(rows.filter((d) => d.pos), {
      x: "season", y: "points", text: (d) => `P${d.pos}`, dy: -7, fontSize: 12,
      fill: (d) => (d.champion ? t.text : t.text2), fontWeight: (d) => (d.champion ? 700 : 400),
      fillOpacity: fade,
    }));
  marks.push(Plot.tip(rows, Plot.pointerX({
    x: "season", y: "points",
    title: (d) => `${d.season}, ${d.teams.map((x) => x.label).join(" / ")}\n` +
      `${fmtPts(d.points)} pts, ${d.pos ? `P${d.pos}` : "unclassified"}${d.champion ? " (champion)" : ""}\n` +
      `${d.wins} wins, ${d.podiums} podiums, ${d.starts} starts`,
  })));

  const svg = Plot.plot({
    width, height, marginLeft: ya.marginLeft, marginRight: 10, marginTop: 22, marginBottom: 28,
    style: style(t),
    x: { type: "band", domain: years, label: null, ticks: yearTicks(years, width - 54), tickSize: 0, tickPadding: 8, padding: 0 },
    y: ya.y,
    marks,
  });
  svg.style.cursor = "pointer";
  svg.addEventListener("click", () => { if (svg.value) onpick?.(svg.value.season); });
  return svg;
}

/**
 * Share of the team's points per season. The 50% rule is an even split with one teammate.
 */
export function shareChart({ rows, selected, width }) {
  const t = theme();
  const first = rows[0].season, last = rows.at(-1).season;
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const data = rows.filter((d) => d.share != null);
  const marks = [
    Plot.gridY([0, 25, 50, 75, 100], { stroke: t.grid, strokeOpacity: 1 }),
    Plot.ruleY([50], { stroke: t.text3, strokeDasharray: "3,3" }),
    Plot.text([50], { y: (d) => d, text: () => "Even split", frameAnchor: "left", textAnchor: "start", dx: 4, dy: -8, fill: t.text2, fontSize: 12, stroke: t.surface, strokeWidth: 3, paintOrder: "stroke" }),
    Plot.dot(data, {
      x: "season", y: "share", r: (d) => (d.season === selected ? 6.5 : 5),
      fill: (d) => d.team.color, stroke: t.surface, strokeWidth: 1.5,
      fillOpacity: (d) => (selected && d.season !== selected ? 0.35 : 1),
    }),
    Plot.tip(data, Plot.pointerX({
      x: "season", y: "share",
      title: (d) => `${d.season}, ${d.teams.map((x) => x.label).join(" / ")}\n${Math.round(d.share)}% of team points\n${fmtPts(d.own)} of ${fmtPts(d.total)}`,
    })),
  ];
  return Plot.plot({
    width, height: 170, marginLeft: 44 + TITLE_ROOM, marginRight: 10, marginTop: 12, marginBottom: 28,
    style: style(t),
    x: { type: "point", domain: years, label: null, ticks: yearTicks(years, width - 54), tickSize: 0, tickPadding: 8, padding: 0.5 },
    y: { domain: [0, 100], ticks: [0, 50, 100], tickFormat: (d) => `${d}%`, tickSize: 0, ...yTitle("Share", 44 + TITLE_ROOM) },
    marks,
  });
}

/** Cumulative points by round for two of the driver's seasons. */
export function compareChart({ a, b, width }) {
  const t = theme();
  const series = (s) => s.by_round.rounds.map((r, i) => ({ season: s.season, round: r, points: s.by_round.points[i] })).filter((d) => d.points != null);
  const da = series(a);
  const db = b ? series(b) : [];
  const ya = yAxis(Math.max(1, ...da.map((d) => d.points), ...db.map((d) => d.points)), "Points", { height: 244 });
  const yMax = ya.top;
  const xMax = Math.max(...da.map((d) => d.round), ...db.map((d) => d.round), 1);
  const ends = [da.at(-1), db.at(-1)].filter(Boolean);
  const color = new Map([[a.season, a.team.color], [b?.season, t.text3]]);
  // Keep the two end labels at least 15px apart.
  const plotH = 300 - 56;
  if (ends.length === 2) {
    const gap = Math.abs(ends[0].points - ends[1].points) / yMax * plotH;
    if (gap < 15) {
      const [hi, lo] = ends[0].points >= ends[1].points ? ends : [ends[1], ends[0]];
      const shift = ((15 - gap) / plotH) * yMax / 2;
      hi.labelY = hi.points + shift; lo.labelY = lo.points - shift;
    }
  }
  const marks = [
    Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
    Plot.ruleY([0], { stroke: t.text3 }),
  ];
  if (db.length) marks.push(Plot.lineY(db, { x: "round", y: "points", stroke: t.text3, strokeWidth: 1.75, strokeDasharray: "5,4" }));
  marks.push(
    Plot.lineY(da, { x: "round", y: "points", stroke: a.team.color, strokeWidth: 2.5, strokeLinejoin: "round", strokeLinecap: "round" }),
    Plot.dot(ends, { x: "round", y: "points", r: 4, fill: (d) => color.get(d.season), stroke: t.surface, strokeWidth: 2 }),
    Plot.text(ends, {
      x: "round", y: (d) => d.labelY ?? d.points, text: (d) => `${d.season} ${fmtPts(d.points)}`,
      textAnchor: "start", dx: 9, fontSize: 12, fontWeight: (d) => (d.season === a.season ? 600 : 400),
      fill: (d) => (d.season === a.season ? t.text : t.text2),
    }),
    Plot.tip([...da, ...db], Plot.pointer({ x: "round", y: "points", title: (d) => `${d.season}, round ${d.round}\n${fmtPts(d.points)} pts` })),
  );
  return Plot.plot({
    width, height: 300 + TITLE_ROOM, marginLeft: ya.marginLeft, marginRight: 84, marginTop: 26, marginBottom: 30 + TITLE_ROOM,
    style: style(t),
    x: { domain: [1, xMax], tickSize: 0, tickPadding: 8, ticks: Math.min(xMax, Math.floor(width / 40)), tickFormat: "d", ...xTitle("Round", 30 + TITLE_ROOM) },
    y: ya.y,
    marks,
  });
}

/**
 * How often the driver finished in each position, plus non-classified results. Each bar is
 * stacked by `split` (see makeSplit), the same colouring the start-to-finish flow uses.
 * Clicking a bar calls onpick({ title, races }).
 */
export function finishChart({ races, width, height = FLOW_HEIGHT, split, onpick }) {
  const t = theme();
  const ran = races.filter(started);
  const maxF = Math.max(0, ...ran.map((r) => r.f ?? 0));
  const OUT = [["NC", "NC"], ["DNF", "Ret"], ["DSQ", "DSQ"]];
  const keyOf = (r) => (r.f ? String(r.f) : OUT.find(([s]) => s === r.s)?.[1] ?? "Ret");
  const keys = [...Array.from({ length: maxF }, (_, i) => String(i + 1)), ...OUT.map(([, l]) => l)];
  const groups = new Map(keys.map((k) => [k, []]));
  for (const r of ran) groups.get(keyOf(r)).push(r);
  let bars = keys.map((k) => ({ k, pos: Number(k) || null, races: groups.get(k) })).filter((d) => d.pos || d.races.length);
  // On narrow charts the non-finishers share one bar, so their labels don't collide.
  const outs = bars.filter((d) => !d.pos);
  if (outs.length > 1 && (width - 50) / bars.length < 26)
    bars = [...bars.filter((d) => d.pos), { k: "Out", pos: null, races: outs.flatMap((d) => d.races), parts: outs }];
  for (const b of bars) b.n = b.races.length;

  // One stacked segment per bar and split, in split order.
  const segs = [];
  for (const b of bars) {
    const m = new Map();
    for (const r of b.races) {
      const s = split(r);
      if (!m.has(s.id)) m.set(s.id, { k: b.k, n: 0, color: s.color, order: s.order, label: s.label });
      m.get(s.id).n++;
    }
    segs.push(...[...m.values()].sort((a, c) => a.order - c.order));
  }

  const per = (width - 50) / Math.max(1, bars.length);
  const marginTop = FLOW_TOP, marginBottom = 28;
  const ya = yAxis(Math.max(1, ...bars.map((d) => d.n)), "Races", { height: height - marginTop - marginBottom });
  const name = (d) => (d.parts ? "Not classified" : d.pos ? `P${d.pos}` : OUT_NAME[d.k]);
  const svg = Plot.plot({
    width, height, marginLeft: ya.marginLeft, marginRight: 10, marginTop, marginBottom,
    style: style(t),
    x: { type: "band", domain: bars.map((d) => d.k), label: null, tickSize: 0, tickPadding: 8, padding: 0.18,
         ticks: bars.filter((d) => !d.pos || per >= 18 || d.pos === 1 || d.pos % 5 === 0).map((d) => d.k) },
    y: ya.y,
    marks: [
      Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
      Plot.barY(segs, { x: "k", y: "n", fill: "color", order: null, insetTop: 0.5 }),
      Plot.ruleY([0], { stroke: t.text3 }),
      per >= 18 ? Plot.text(bars.filter((d) => d.n), { x: "k", y: "n", text: "n", dy: -7, fontSize: 12, fill: t.text2 }) : null,
      Plot.tip(bars, Plot.pointerX({
        x: "k", y: "n",
        title: (d) => {
          const parts = segs.filter((s) => s.k === d.k);
          const head = d.parts
            ? `Not classified: ${d.n}\n${d.parts.map((p) => `${OUT_NAME[p.k]} ${p.n}`).join(", ")}`
            : `${name(d)}: ${d.n} race${d.n === 1 ? "" : "s"}`;
          return parts.length > 1 ? `${head}\n${parts.map((p) => `${p.label} ${p.n}`).join(", ")}` : head;
        },
      })),
    ],
  });
  svg.style.cursor = "pointer";
  svg.addEventListener("click", () => {
    const d = svg.value;
    if (d) onpick?.({ key: `bar:${d.k}`, title: name(d), races: d.races });
  });
  return svg;
}

// ---- Start to finish flow ----

export const GRID_BANDS = [
  { id: "pole", label: "Pole", test: (g) => g === 1 },
  { id: "front", label: "P2–P3", test: (g) => g >= 2 && g <= 3 },
  { id: "mid", label: "P4–P10", test: (g) => g >= 4 && g <= 10 },
  { id: "back", label: "P11 or lower", test: (g) => g >= 11 },
  { id: "pit", label: "Pit lane", test: () => false },
];
export const FINISH_BANDS = [
  { id: "win", label: "Win", test: (f) => f === 1 },
  { id: "podium", label: "P2–P3", test: (f) => f >= 2 && f <= 3 },
  { id: "mid", label: "P4–P10", test: (f) => f >= 4 && f <= 10 },
  { id: "back", label: "P11 or lower", test: (f) => f >= 11 },
  { id: "out", label: "Didn't finish", test: () => false },
];

export const finishBand = (r) => (r.f != null ? FINISH_BANDS.find((b) => b.test(r.f)) : FINISH_BANDS.at(-1));

/** Shared geometry, so the flow and the bar chart line up side by side. */
export const FLOW_TOP = 26, FLOW_BODY = 300, FLOW_HEIGHT = FLOW_TOP + FLOW_BODY + 28;

/**
 * How the start-to-finish flow and the finishing-position bars are coloured. Both charts
 * use the same split, so a colour means the same thing in each. Returns r => { id, label, color, order }.
 *   ramp: the result band, in one team colour from darkest (win) to palest (outside the points).
 *   team: the team driven for.
 *   gain: whether the driver gained or lost places from the grid.
 */
export function makeSplit(look, { base, teamOf, teamOrder = [] }) {
  const t = theme();
  if (look === "team") {
    return (r) => {
      const tm = teamOf(r);
      const i = tm ? teamOrder.indexOf(tm.constructor_id) : -1;
      return tm ? { id: tm.constructor_id, label: tm.name ?? tm.label, color: tm.color, order: i < 0 ? 99 : i } : { id: "?", label: "Unknown", color: t.muted, order: 100 };
    };
  }
  if (look === "gain") {
    const G = {
      up: { id: "up", label: "Gained places", color: t.good, order: 0 },
      same: { id: "same", label: "Held position", color: t.text3, order: 1 },
      down: { id: "down", label: "Lost places", color: t.bad, order: 2 },
      out: { id: "out", label: "Didn't finish", color: t.muted, order: 3 },
    };
    return (r) => {
      if (r.f == null) return G.out;
      const g = r.pl ? 99 : r.g;
      if (g == null || g === r.f) return G.same;
      return r.f < g ? G.up : G.down;
    };
  }
  const RAMP = {
    win: mix(base, t.text, 0.38),
    podium: base,
    mid: mix(t.surface, base, 0.55),
    back: mix(t.surface, base, 0.26),
    out: t.muted,
  };
  return (r) => {
    const b = finishBand(r);
    return { id: b.id, label: b.label, color: RAMP[b.id], order: FINISH_BANDS.indexOf(b) };
  };
}

/** Group started races into grid band -> finish band -> split links. Races with no known grid are counted apart. */
export function flowData(races, split) {
  const links = new Map();
  let unknown = 0;
  for (const r of races.filter(started)) {
    const g = r.pl ? GRID_BANDS.at(-1) : r.g != null ? GRID_BANDS.find((b) => b.test(r.g)) : null;
    if (!g) { unknown++; continue; }
    const f = finishBand(r);
    const s = split(r);
    const key = `${g.id}>${f.id}>${s.id}`;
    if (!links.has(key)) links.set(key, { key, from: g.id, to: f.id, split: s, races: [] });
    links.get(key).races.push(r);
  }
  return { links: [...links.values()], unknown };
}
