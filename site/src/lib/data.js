import { readable } from "./color.js";

const cache = new Map();

function surface() {
  return getComputedStyle(document.documentElement).getPropertyValue("--surface").trim() || "#ffffff";
}

/** Clamp every team colour into the chart lightness band for the white sheet. */
function fixColors(d) {
  const s = surface();
  for (const t of Object.values(d.teams ?? {})) t.color = readable(t.color, s);
  for (const x of d.seasons ?? []) {
    if (x.champion_team) x.champion_team.color = readable(x.champion_team.color, s);
    for (const t of x.teams ?? []) t.color = readable(t.color, s);
  }
  for (const x of d.lineage ?? []) x.color = readable(x.color, s);
  for (const x of [...(d.driver_seasons ?? []), ...(d.constructor_seasons ?? []), ...(d.driver_team_seasons ?? [])]) if (x.c) x.c = readable(x.c, s);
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
export const getDrivers = () => load("drivers.json");
export const getDriver = (id) => load(`driver/${id}.json`);
export const getConstructors = () => load("constructors.json");
export const getConstructor = (id) => load(`constructor/${id}.json`);
export const getEras = () => load("eras.json");
export const getAllTime = () => load("alltime.json");
