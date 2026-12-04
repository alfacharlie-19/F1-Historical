// Scenario planner: championship standings after "what if" results for races still to come.
// Pure functions over a season JSON file (no Svelte, no DOM), so Node tests can run them.
//
// picks: { [round]: { race: { driverId: pos }, sprint: { driverId: pos }, fl: driverId | null,
//                     teams?: { driverId: teamId } } }
// A pick of 0 means "scores nothing". A driver with no pick for a session scores nothing too,
// or with { rest: "average" } their season average for it (see seasonAverages). Constructors
// score from their drivers.

const MAX_POS = 40;

/** Rounds after `fromRound`, in order. */
export function roundsAfter(season, fromRound) {
  return season.races.filter((r) => r.round > fromRound);
}

/** Can the planner model this season? (Not seasons where only the best results counted.) */
export function isSupported(season) {
  return Boolean(season.rules?.supported);
}

/**
 * Multiplier and fastest-lap points for a race. By default only scheduled changes apply
 * (2014 Abu Dhabi double points); half points for stopped races are an outcome, not a rule,
 * so they apply only with `{ adjustments: "all" }` (used to replay real seasons).
 */
function raceFactors(race, rule, opts) {
  const adj = race.adjust;
  const use = adj && (opts.adjustments === "all" || adj.multiplier > 1);
  return {
    mult: use ? adj.multiplier : 1,
    fl: use && adj.fastest_lap != null ? adj.fastest_lap : rule.fastest_lap,
  };
}

/** Most points one competitor can score at a race weekend. */
export function maxForRace(season, champ, race, opts = {}) {
  const rule = season.rules[champ];
  const { mult, fl } = raceFactors(race, rule, opts);
  const cars = champ === "constructor" ? 2 : 1;
  const top = (t) => (t ?? []).slice(0, cars).reduce((a, b) => a + b, 0);
  return top(rule.race) * mult + (race.sprint ? top(rule.sprint) : 0) + (fl || 0);
}

/** Most points still available after `round` (all later rounds in the season). */
export function maxLeftAfter(season, champ, round, opts = {}) {
  return roundsAfter(season, round).reduce((s, r) => s + maxForRace(season, champ, r, opts), 0);
}

/**
 * Each driver's average points so far, for drivers entered at the starting round:
 * Map driverId -> { race, sprint }. race is Grand Prix points (fastest lap included) per
 * Grand Prix entered; sprint is sprint points per sprint weekend entered. Rounded to 0.1.
 * Empty at the start of the season.
 */
export function seasonAverages(season, fromRound) {
  const done = season.races.filter((r) => r.completed);
  const k = done.filter((r) => r.round <= fromRound).length - 1;
  const out = new Map();
  if (k < 0) return out;
  const sprintPts = season.rules?.driver?.sprint ?? [];
  const r1 = (x) => Math.round(x * 10) / 10;
  for (const d of season.standings.driver.competitors) {
    const res = d.results ?? [];
    if (!res[k]) continue;
    let race = 0, races = 0, sprint = 0, sprints = 0;
    res.slice(0, k + 1).forEach((x, i) => {
      if (!x) return;
      const sp = Number(x.sp) >= 1 ? sprintPts[Number(x.sp) - 1] ?? 0 : 0;
      race += (x.p ?? 0) - sp;
      races++;
      if (done[i].sprint) { sprint += sp; sprints++; }
    });
    out.set(d.id, { race: races ? r1(race / races) : 0, sprint: sprints ? r1(sprint / sprints) : 0 });
  }
  return out;
}

function teamAt(results, k) {
  for (let i = Math.min(k, results.length - 1); i >= 0; i--) if (results[i]?.t) return results[i].t;
  return results.find((x) => x?.t)?.t ?? null;
}

/** Count of Grand Prix finishes in each position, for countback. */
function emptyCounts() {
  return new Array(MAX_POS + 1).fill(0);
}

function sortTable(rows) {
  const key = (r) => Math.round(r.points * 1e6);
  rows.sort((a, b) => {
    if (a.excluded !== b.excluded) return a.excluded ? 1 : -1;
    if (key(a) !== key(b)) return key(b) - key(a);
    for (let p = 1; p <= MAX_POS; p++) if (a.counts[p] !== b.counts[p]) return b.counts[p] - a.counts[p];
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
  let prev = null;
  rows.forEach((r, i) => {
    const same =
      prev && prev.excluded === r.excluded && key(prev) === key(r) &&
      prev.counts.every((c, p) => c === r.counts[p]);
    r.pos = same ? prev.pos : i + 1;
    prev = r;
  });
  return rows;
}

/** Leader's margin over the next eligible competitor in a sorted table. */
function margin(rows) {
  const live = rows.filter((r) => !r.excluded);
  if (live.length < 2) return null;
  return { leader: live[0].id, gap: live[0].points - live[1].points };
}

/**
 * Standings for one championship after `fromRound` plus the picked results.
 * Returns { rows, rounds, decided } where rows are sorted by projected position and carry
 * start and end points/positions, points after each planned round, and title chances.
 */
export function runScenario(season, champ, fromRound, picks = {}, opts = {}) {
  const st = season.standings[champ];
  const rule = season.rules[champ];
  if (!st || !rule) return { rows: [], rounds: [], decided: null };

  const done = season.races.filter((r) => r.completed).map((r) => r.round);
  const k = done.filter((r) => r <= fromRound).length - 1; // last result index included
  const j = st.rounds.indexOf(fromRound);
  const maxPos = rule.countback === "scoring" ? rule.race.length : MAX_POS;
  const drivers = season.standings.driver.competitors;

  // Each driver's team at the starting round, for constructor points.
  const team = new Map(drivers.map((d) => [d.id, teamAt(d.results ?? [], Math.max(k, 0))]));

  const rows = st.competitors.map((c) => ({
    id: c.id,
    excluded: Boolean(c.excluded),
    startPoints: j >= 0 ? c.by_round.points[j] ?? 0 : 0,
    startPos: j >= 0 ? c.by_round.pos[j] ?? null : null,
    points: j >= 0 ? c.by_round.points[j] ?? 0 : 0,
    counts: emptyCounts(),
    series: [],
  }));
  const byId = new Map(rows.map((r) => [r.id, r]));

  // Countback finishes from real races up to the starting round.
  for (const d of drivers) {
    (d.results ?? []).slice(0, k + 1).forEach((x) => {
      if (!x || x.s !== "Finished") return;
      const pos = Number(x.f);
      if (!(pos >= 1 && pos <= maxPos)) return;
      const r = byId.get(champ === "driver" ? d.id : x.t);
      if (r) r.counts[pos]++;
    });
  }

  const planned = roundsAfter(season, fromRound);
  const averages = opts.rest === "average" ? seasonAverages(season, fromRound) : new Map();
  // Run through opts.through (the end of the plan; races without picks score nothing),
  // or else through the last round with picks.
  const lastPicked = Math.max(
    fromRound,
    Math.min(opts.through ?? 0, planned.at(-1)?.round ?? 0),
    ...planned.filter((r) => hasPicks(picks[r.round])).map((r) => r.round),
  );

  for (const race of planned) {
    if (race.round > lastPicked) break;
    const p = picks[race.round] ?? {};
    const { mult, fl } = raceFactors(race, rule, opts);
    const target = (driverId) =>
      byId.get(champ === "driver" ? driverId : p.teams?.[driverId] ?? team.get(driverId));

    for (const [d, pos] of Object.entries(p.race ?? {})) {
      const r = target(d);
      if (!r || !pos) continue;
      r.points += (rule.race[pos - 1] ?? 0) * mult;
      if (pos <= maxPos) r.counts[pos]++;
    }
    if (race.sprint && rule.sprint) {
      for (const [d, pos] of Object.entries(p.sprint ?? {})) {
        const r = target(d);
        if (r && pos) r.points += rule.sprint[pos - 1] ?? 0;
      }
    }
    for (const [d, avg] of averages) {
      const r = target(d);
      if (!r) continue;
      if (p.race?.[d] == null) r.points += avg.race * mult;
      if (race.sprint && rule.sprint && p.sprint?.[d] == null) r.points += avg.sprint;
    }
    if (fl && p.fl) {
      const pos = p.race?.[p.fl];
      const ok = rule.fastest_lap_rule === "top10" ? pos >= 1 && pos <= 10 : true;
      const r = target(p.fl);
      if (ok && r) r.points += fl;
    }
    for (const r of rows) r.series.push({ round: race.round, points: r.points });
    sortTable(rows);
    for (const r of rows) r.series.at(-1).pos = r.pos;
  }
  sortTable(rows);

  const endRound = lastPicked;
  const left = maxLeftAfter(season, champ, endRound, opts);
  const leaderPts = rows.find((r) => !r.excluded)?.points ?? 0;
  for (const r of rows) {
    r.maxPossible = r.points + left;
    r.chance = r.excluded
      ? "excluded"
      : r.pos === 1 && rows.filter((x) => !x.excluded && x.points === r.points).length === 1
        ? "leads"
        : r.maxPossible > leaderPts
          ? "can win"
          : r.maxPossible === leaderPts
            ? "countback"
            : "out";
  }

  return {
    rows,
    rounds: planned.filter((r) => r.round <= endRound).map((r) => r.round),
    endRound,
    maxLeft: left,
    decided: decidedAt(season, champ, fromRound, rows, opts),
  };
}

function hasPicks(p) {
  return Boolean(p && (Object.keys(p.race ?? {}).length || Object.keys(p.sprint ?? {}).length || p.fl));
}

/**
 * First round after which the leader can't be caught: real rounds up to the start,
 * then the planned ones. Returns { round, leader, planned } or null.
 */
function decidedAt(season, champ, fromRound, rows, opts) {
  const st = season.standings[champ];
  for (let i = 0; i < st.rounds.length && st.rounds[i] <= fromRound; i++) {
    const table = st.competitors
      .filter((c) => !c.excluded && c.by_round.points[i] != null)
      .map((c) => ({ id: c.id, points: c.by_round.points[i] }))
      .sort((a, b) => b.points - a.points);
    if (table.length < 2) continue;
    const gap = table[0].points - table[1].points;
    if (gap > maxLeftAfter(season, champ, st.rounds[i], opts)) {
      const leader = st.competitors.find((c) => c.id === table[0].id);
      if (leader.by_round.pos[i] === 1) return { round: st.rounds[i], leader: table[0].id, planned: false };
    }
  }
  const live = rows.filter((r) => !r.excluded);
  if (live.length < 2) return null;
  const n = live[0].series.length;
  for (let s = 0; s < n; s++) {
    const pts = live.map((r) => ({ id: r.id, points: r.series[s].points, pos: r.series[s].pos }));
    pts.sort((a, b) => b.points - a.points);
    const round = live[0].series[s].round;
    if (pts[0].points - pts[1].points > maxLeftAfter(season, champ, round, opts)) {
      return { round, leader: pts[0].id, planned: true };
    }
  }
  return null;
}

/**
 * Real results for rounds after `fromRound`, as picks. Used by tests to replay a season and
 * by the page's "fill with what happened" preset for past seasons. Every driver gets a pick
 * for every round (0 when they didn't finish or didn't take part), so no season average
 * fills a gap.
 */
export function actualPicks(season, fromRound) {
  const done = season.races.filter((r) => r.completed).map((r) => r.round);
  const out = {};
  for (const d of season.standings.driver.competitors) {
    (d.results ?? []).forEach((x, i) => {
      const round = done[i];
      if (!x || round <= fromRound) return;
      const p = (out[round] ??= { race: {}, sprint: {}, fl: null, teams: {} });
      if (x.t) p.teams[d.id] = x.t;
      if (x.s === "Finished" && Number(x.f) >= 1) p.race[d.id] = Number(x.f);
      if (Number(x.sp) >= 1) p.sprint[d.id] = Number(x.sp);
      if (x.fl) p.fl = d.id;
    });
  }
  const sprintRound = new Set(season.races.filter((r) => r.sprint).map((r) => r.round));
  for (const [round, p] of Object.entries(out)) {
    for (const d of season.standings.driver.competitors) {
      p.race[d.id] ??= 0;
      if (sprintRound.has(Number(round))) p.sprint[d.id] ??= 0;
    }
  }
  return out;
}

/** Who holds each position in one session's picks: Map pos -> driverId. */
export function takenBy(session) {
  return new Map(Object.entries(session ?? {}).filter(([, pos]) => pos >= 1).map(([d, pos]) => [pos, d]));
}

// ---- URL state ----
// Picks as "19r:max-verstappen:1,19s:lando-norris:2,19f:max-verstappen" (r race, s sprint,
// f fastest lap). Position 0 means "scores nothing". Driver ids never contain ":" or ",".

export function encodePicks(picks) {
  const out = [];
  for (const [round, p] of Object.entries(picks).sort((a, b) => a[0] - b[0])) {
    for (const [d, pos] of Object.entries(p.race ?? {})) out.push(`${round}r:${d}:${pos}`);
    for (const [d, pos] of Object.entries(p.sprint ?? {})) out.push(`${round}s:${d}:${pos}`);
    if (p.fl) out.push(`${round}f:${p.fl}`);
  }
  return out.join(",");
}

export function decodePicks(s) {
  const picks = {};
  for (const part of (s ?? "").split(",")) {
    const m = /^(\d+)([rsf]):([^:]+)(?::(\d+))?$/.exec(part);
    if (!m) continue;
    const [, round, kind, d, pos] = m;
    const p = (picks[round] ??= { race: {}, sprint: {}, fl: null });
    if (kind === "f") p.fl = d;
    else if (pos != null) p[kind === "r" ? "race" : "sprint"][d] = Number(pos);
  }
  return picks;
}

/**
 * Set one driver's position in one session, freeing it from whoever had it.
 * pos 0 means "scores nothing"; null clears the pick. Returns new picks (input untouched).
 */
export function setPick(picks, round, session, driverId, pos) {
  const next = structuredClone(picks);
  const p = (next[round] ??= { race: {}, sprint: {}, fl: null });
  const s = (p[session] ??= {});
  if (pos) for (const [d, x] of Object.entries(s)) if (x === pos) delete s[d];
  if (pos == null) delete s[driverId];
  else s[driverId] = pos;
  return next;
}
