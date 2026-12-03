// Turns a season JSON file into what the Season page draws, as of a chosen round.

const NO_START = new Set(["DNQ", "DNP", "DNS"]);

export function completedRounds(season) {
  return season.races.filter((r) => r.completed).map((r) => r.round);
}

/** Team a driver drove for, as of result index k (last known team at or before k). */
function teamAsOf(results, k) {
  for (let i = Math.min(k, results.length - 1); i >= 0; i--) if (results[i]?.t) return results[i].t;
  return results.find((x) => x?.t)?.t ?? null;
}

function emptyStats() {
  return { starts: 0, wins: 0, poles: 0, podiums: 0, fastest_laps: 0, dnfs: 0 };
}

/**
 * Competitors for one championship as of `asOf` round, with stats counted up to that round.
 * Returns rows sorted by championship position.
 */
export function competitorsAsOf(season, champ, asOf) {
  const st = season.standings[champ];
  if (!st) return [];
  const j = st.rounds.indexOf(asOf);
  const done = completedRounds(season);
  const k = done.indexOf(asOf);

  // Stats from the per-round driver results (Grand Prix only, not sprints).
  const drv = season.standings.driver.competitors;
  const statsBy = new Map();
  const startedRaces = new Map(); // constructor -> Set(result index)
  for (const d of drv) {
    const ds = emptyStats();
    (d.results ?? []).slice(0, k + 1).forEach((x, i) => {
      if (!x || !x.f) return;
      const started = !NO_START.has(x.s);
      const pos = Number(x.f);
      const add = (s) => {
        if (pos === 1) s.wins++;
        if (pos >= 1 && pos <= 3) s.podiums++;
        if (x.q) s.poles++;
        if (x.fl) s.fastest_laps++;
        if (x.s === "DNF") s.dnfs++;
      };
      if (started) ds.starts++;
      add(ds);
      if (champ === "constructor" && x.t) {
        if (!statsBy.has(x.t)) statsBy.set(x.t, emptyStats());
        add(statsBy.get(x.t));
        if (started) {
          if (!startedRaces.has(x.t)) startedRaces.set(x.t, new Set());
          startedRaces.get(x.t).add(i);
        }
      }
    });
    if (champ === "driver") statsBy.set(d.id, ds);
  }
  for (const [t, set] of startedRaces) statsBy.get(t).starts = set.size;

  const rows = st.competitors.map((c) => {
    const team = champ === "driver" ? teamAsOf(c.results ?? [], k) : c.id;
    const info = champ === "driver" ? season.drivers[c.id] : season.teams[c.id];
    const teamInfo = season.teams[team];
    return {
      id: c.id,
      champ,
      name: champ === "driver" ? info?.name ?? c.id : info?.label ?? c.id,
      short: champ === "driver" ? info?.code || info?.last || c.id : info?.name ?? c.id,
      nat: champ === "driver" ? info?.nat : null,
      team,
      teams: champ === "driver" ? c.teams ?? [] : [c.id],
      constructor_id: teamInfo?.constructor_id,
      color: teamInfo?.color ?? "#888888",
      pos: c.by_round.pos[j],
      points: c.by_round.points[j] ?? 0,
      gross: c.by_round.gross[j] ?? 0,
      excluded: c.excluded,
      series: st.rounds.map((r, i) => ({
        round: r,
        points: c.by_round.points[i],
        gross: c.by_round.gross[i],
        pos: c.by_round.pos[i],
      })),
      results: c.results,
      ...(statsBy.get(c.id) ?? emptyStats()),
    };
  });
  rows.sort((a, b) => (a.pos ?? 999) - (b.pos ?? 999) || b.points - a.points);
  return rows;
}

/** Leader for a stat; ties listed together. */
export function leaders(rows, key) {
  const max = Math.max(0, ...rows.map((r) => r[key]));
  if (!max) return { value: 0, rows: [] };
  return { value: max, rows: rows.filter((r) => r[key] === max) };
}
