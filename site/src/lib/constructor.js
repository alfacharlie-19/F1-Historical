// Charts for the Constructors page.
import * as Plot from "@observablehq/plot";
import { cssVar } from "./charts.js";
import { fmtPts } from "./format.js";
import { mix, yearTicks } from "./driver.js";

function theme() {
  return {
    text: cssVar("--text"), text2: cssVar("--text-2"), text3: cssVar("--text-3"),
    grid: cssVar("--line"), muted: cssVar("--muted-series"), surface: cssVar("--surface"),
  };
}
const style = (t) => ({ color: t.text2, fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" });

// The top scorer gets the full team colour; each next driver a lighter tint of it.
const TINTS = [0, 0.38, 0.6, 0.74, 0.84];

/**
 * Points per season, one stacked segment per driver (most points at the bottom), in the
 * team colour. mode "share" scales each season to 100%. The label above each bar is the
 * constructors' championship position. Clicking a bar calls onpick(season).
 */
export function lineupChart({ rows, names, mode, selected, width, onpick }) {
  const t = theme();
  const first = rows[0].season, last = rows.at(-1).season;
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const per = (width - 54) / years.length;
  const share = mode === "share";
  const fade = (d) => (selected && d.season !== selected ? 0.3 : 1);

  const segs = [];
  for (const s of rows) {
    const total = s.points;
    let y = 0;
    s.drivers.filter((x) => x.points > 0).forEach((x, i) => {
      const v = share ? (x.points / total) * 100 : x.points;
      segs.push({
        season: s.season, id: x.id, points: x.points, share: (x.points / total) * 100,
        y1: y, y2: y + v, fill: mix(s.team.color, t.surface, TINTS[Math.min(i, TINTS.length - 1)]),
        row: s,
      });
      y += v;
    });
  }
  const tops = rows.filter((s) => s.pos && s.points > 0);

  const marks = [
    Plot.gridY(share ? [0, 25, 50, 75, 100] : undefined, { stroke: t.grid, strokeOpacity: 1 }),
    Plot.rectY(segs, {
      x: "season", y1: "y1", y2: "y2", fill: "fill", fillOpacity: fade,
      stroke: t.surface, strokeWidth: per > 10 ? 1 : 0.5,
      insetLeft: per > 12 ? 2 : 0.5, insetRight: per > 12 ? 2 : 0.5,
    }),
    Plot.ruleY([0], { stroke: t.text3 }),
  ];
  if (share) marks.push(Plot.ruleY([50], { stroke: t.text3, strokeDasharray: "3,3" }));
  if (!share && per >= 20)
    marks.push(Plot.text(tops, {
      x: "season", y: "points", text: (d) => `P${d.pos}`, dy: -7, fontSize: 10.5,
      fill: (d) => (d.champion ? t.text : t.text2), fontWeight: (d) => (d.champion ? 700 : 400),
      fillOpacity: fade,
    }));
  marks.push(Plot.tip(segs, Plot.pointer({
    x: "season", y: (d) => (d.y1 + d.y2) / 2,
    title: (d) => `${d.season}, ${names[d.id]?.name ?? d.id}\n` +
      `${fmtPts(d.points)} pts, ${Math.round(d.share)}% of the team's ${fmtPts(d.row.points)}` +
      (d.row.pos ? `\nTeam ${d.row.champion ? "won the constructors' title" : `P${d.row.pos} for constructors`}` : ""),
  })));

  const svg = Plot.plot({
    width, height: 280, marginLeft: 44, marginRight: 10, marginTop: 22, marginBottom: 28,
    style: style(t),
    x: { type: "band", domain: years, label: null, ticks: yearTicks(years, width - 54), tickSize: 0, tickPadding: 8, padding: 0 },
    y: share
      ? { domain: [0, 100], ticks: [0, 50, 100], tickFormat: (d) => `${d}%`, label: null, tickSize: 0 }
      : { label: "Points", tickSize: 0, nice: true },
    marks,
  });
  svg.style.cursor = "pointer";
  svg.addEventListener("click", () => { if (svg.value) onpick?.(svg.value.season); });
  return svg;
}

/** Wins per season, with 1-2 finishes as the darker part of each bar. */
export function winsChart({ rows, selected, width, onpick }) {
  const t = theme();
  const first = rows[0].season, last = rows.at(-1).season;
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const per = (width - 54) / years.length;
  const fade = (d) => (selected && d.season !== selected ? 0.3 : 1);
  const inset = { insetLeft: per > 12 ? 2 : 0.5, insetRight: per > 12 ? 2 : 0.5 };
  const data = rows.filter((s) => s.wins);
  const svg = Plot.plot({
    width, height: 190, marginLeft: 44, marginRight: 10, marginTop: 18, marginBottom: 28,
    style: style(t),
    x: { type: "band", domain: years, label: null, ticks: yearTicks(years, width - 54), tickSize: 0, tickPadding: 8, padding: 0 },
    y: { label: "Wins", tickSize: 0, nice: true, domain: [0, Math.max(1, ...rows.map((s) => s.wins))] },
    marks: [
      Plot.gridY({ stroke: t.grid, strokeOpacity: 1 }),
      Plot.barY(data, { x: "season", y: "wins", fill: (d) => mix(d.team.color, t.surface, 0.45), fillOpacity: fade, ...inset }),
      Plot.barY(data, { x: "season", y: "one_twos", fill: (d) => d.team.color, fillOpacity: fade, ...inset }),
      Plot.ruleY([0], { stroke: t.text3 }),
      per >= 20 ? Plot.text(data, { x: "season", y: "wins", text: "wins", dy: -7, fontSize: 10.5, fill: t.text2, fillOpacity: fade }) : null,
      Plot.tip(data, Plot.pointerX({
        x: "season", y: "wins",
        title: (d) => `${d.season}: ${d.wins} win${d.wins === 1 ? "" : "s"} from ${d.races} race${d.races === 1 ? "" : "s"}` +
          (d.one_twos ? `\n${d.one_twos} one-two finish${d.one_twos === 1 ? "" : "es"}` : "") +
          `\n${d.poles} pole${d.poles === 1 ? "" : "s"}, ${d.podiums} podium${d.podiums === 1 ? "" : "s"}`,
      })),
    ],
  });
  svg.style.cursor = "pointer";
  svg.addEventListener("click", () => { if (svg.value) onpick?.(svg.value.season); });
  return svg;
}
