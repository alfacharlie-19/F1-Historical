import { readable } from "./color.js";

const cache = new Map();

function surface() {
  return getComputedStyle(document.documentElement).getPropertyValue("--surface").trim() || "#ffffff";
}

/** Make every team colour readable on the current surface (light or dark). */
function fixColors(d) {
  const s = surface();
  for (const t of Object.values(d.teams ?? {})) t.color = readable(t.color, s);
  for (const x of d.seasons ?? []) if (x.champion_team) x.champion_team.color = readable(x.champion_team.color, s);
  return d;
}

function load(path) {
  if (!cache.has(path)) {
    cache.set(
      path,
      fetch(`./data/${path}`).then((r) => {
        if (!r.ok) throw new Error(`${path}: ${r.status}`);
        return r.json().then(fixColors);
      }),
    );
  }
  return cache.get(path);
}

export const getIndex = () => load("index.json");
export const getSeason = (year) => load(`season/${year}.json`);
export const getRace = (year, round) => load(`race/${year}-${String(round).padStart(2, "0")}.json`);
