// Aggregation and charts for the Eras page. eras.json holds one row per driver-season and
// per constructor-season; everything here sums those rows over a range of years.
import * as Plot from "@observablehq/plot";
import { cssVar, withTable, yTitle, TITLE_ROOM } from "./charts.js";
import { mix, yearTicks } from "./driver.js";

/**
 * Sum per-season rows for seasons from..to into one row per competitor. Adds years (first,
 * last, count), the most-raced team (drivers) and rates per start.
 */
export function aggregate(rows, from, to) {
  const m = new Map();
  for (const r of rows) {
    if (r.y < from || r.y > to) continue;
    let a = m.get(r.id);
    if (!a) {
      a = { id: r.id, st: 0, w: 0, p: 0, pd: 0, pr: 0, one: 0, fl: 0, ch: 0, seasons: 0, first: r.y, last: r.y, teams: new Map() };
      m.set(r.id, a);
    }
    for (const k of ["st", "w", "p", "pd", "pr", "one", "fl", "ch"]) a[k] += r[k] ?? 0;
    a.seasons++;
    a.first = Math.min(a.first, r.y);
    a.last = Math.max(a.last, r.y);
    const tk = r.team ?? r.id;
    const t = a.teams.get(tk) ?? { n: 0, color: r.c };
    t.n++;
    t.color = r.c;
    a.teams.set(tk, t);
  }
  return [...m.values()].map((a) => {
    const [team, t] = [...a.teams].sort((x, y) => y[1].n - x[1].n)[0] ?? [];
    const rate = (n) => (a.st ? n / a.st : 0);
    return {
      ...a, team, color: t?.color ?? "#999999",
      wr: rate(a.w), prr: rate(a.p), pdr: rate(a.pd), prr2: rate(a.pr),
    };
  });
}

/** Leaders order: titles, then wins, then win rate. */
export const byDominance = (a, b) => b.ch - a.ch || b.w - a.w || b.wr - a.wr || b.pd - a.pd;

/** Constructors order: wins first, since the constructors' title only started in 1958. */
export const byWins = (a, b) => b.w - a.w || b.ch - a.ch || b.wr - a.wr || b.p - a.p;

export const pct = (x, digits = 0) => `${(x * 100).toFixed(digits)}%`;

const near = (a, b) => {
  const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  return Math.hypot(...p(a).map((v, i) => v - p(b)[i])) < 70;
};

/**
 * Teams to colour in the wins chart: the `n` with most wins in the range, in that order.
 * A team whose colour is close to an earlier one's gets a lighter tint, so neighbours in
 * the stack stay apart.
 */
export function topTeams(conRows, from, to, n = 6) {
  const surface = cssVar("--surface");
  const agg = aggregate(conRows, from, to).filter((a) => a.w > 0).sort((a, b) => b.w - a.w || b.p - a.p);
  const out = [];
  for (const a of agg.slice(0, n)) {
    const tint = out.some((o) => near(o.color, a.color)) ? 0.5 : 0;
    out.push({ id: a.id, w: a.w, tint, color: tint ? mix(a.color, surface, tint) : a.color });
  }
  return out;
}

/**
 * Share of each season's races won, stacked by constructor. Top teams keep their colour
 * (same order bottom to top in every season); everyone else is one grey "Other" block.
 */
export function winsShareChart({ conRows, seasons, names, top, width, onpick }) {
  const t = {
    text2: cssVar("--text-2"), text3: cssVar("--text-3"), grid: cssVar("--line"),
    muted: cssVar("--muted-series"), surface: cssVar("--surface"),
  };
  const years = seasons.map((s) => s.season);
  const rank = new Map(top.map((x, i) => [x.id, x]));
  const segs = [];
  for (const s of seasons) {
    const rows = conRows.filter((r) => r.y === s.season && r.w > 0);
    const races = s.completed || 1;
    let y = 0;
    const mine = top.map((x) => rows.find((r) => r.id === x.id)).filter(Boolean);
    for (const r of mine) {
      const v = (r.w / races) * 100;
      const x = rank.get(r.id);
      segs.push({ season: s.season, id: r.id, wins: r.w, races, y1: y, y2: y + v,
        fill: x.tint ? mix(r.c, t.surface, x.tint) : r.c, name: names[r.id]?.name ?? r.id });
      y += v;
    }
    const rest = rows.filter((r) => !rank.has(r.id));
    if (rest.length) {
      const w = rest.reduce((n, r) => n + r.w, 0);
      const v = (w / races) * 100;
      const who = rest.sort((a, b) => b.w - a.w).map((r) => `${names[r.id]?.name ?? r.id} ${r.w}`);
      segs.push({ season: s.season, id: "_other", wins: w, races, y1: y, y2: y + v, fill: t.muted,
        name: who.length > 4 ? `${who.slice(0, 4).join(", ")} and ${who.length - 4} more` : who.join(", ") });
    }
  }
  const per = (width - 54) / years.length;
  const inset = per > 12 ? 2 : 0.5;
  const svg = Plot.plot({
    width, height: 260, marginLeft: 44 + TITLE_ROOM, marginRight: 10, marginTop: 12, marginBottom: 28,
    style: { color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
    x: { type: "band", domain: years, label: null, ticks: yearTicks(years, width - 54), tickSize: 0, tickPadding: 8, padding: 0 },
    y: { domain: [0, 100], ticks: [0, 25, 50, 75, 100], tickFormat: (d) => `${d}%`, tickSize: 0, ...yTitle("Share of wins", 44 + TITLE_ROOM) },
    marks: [
      Plot.gridY([25, 50, 75, 100], { stroke: t.grid, strokeOpacity: 1 }),
      Plot.rectY(segs, { x: "season", y1: "y1", y2: "y2", fill: "fill", stroke: t.surface, strokeWidth: per > 10 ? 1 : 0.5, insetLeft: inset, insetRight: inset }),
      Plot.ruleY([0], { stroke: t.text3 }),
      Plot.tip(segs, Plot.pointer({
        x: "season", y: (d) => (d.y1 + d.y2) / 2,
        title: (d) => d.id === "_other"
          ? `${d.season}, other teams\n${d.name}`
          : `${d.season}, ${d.name}\n${d.wins} of ${d.races} race${d.races === 1 ? "" : "s"} won (${Math.round((d.wins / d.races) * 100)}%)`,
      })),
    ],
  });
  svg.style.cursor = "pointer";
  svg.addEventListener("click", () => { if (svg.value) onpick?.(svg.value.season); });
  return withTable(svg, ["Season", "Team", "Wins", "Share of races"],
    segs.map((d) => [String(d.season), d.id === "_other" ? `Other: ${d.name}` : d.name, String(d.wins), `${Math.round((d.wins / d.races) * 100)}%`]));
}
