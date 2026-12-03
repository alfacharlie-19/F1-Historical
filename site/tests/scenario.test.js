// Replay tests for the scenario planner: start from a real round, enter what actually
// happened in the rest of the season, and the planner must land on the official final
// standings. Run with `npm test` in site/ (needs data/site from the pipeline build).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { runScenario, actualPicks, maxForRace, isSupported } from "../src/lib/scenario.js";

const DATA = new URL("../../data/site/season/", import.meta.url);
const load = (y) => JSON.parse(readFileSync(new URL(`${y}.json`, DATA)));
const have = existsSync(new URL("2026.json", DATA));

// Seasons whose final standings include something a race result can't express.
// Key: "season:champ", value: rounds before which a replay can't match.
const KNOWN = {
  "1995:constructor": "points penalty applied at round 2 (Brazil fuel irregularity)",
  "2000:constructor": "points penalty applied at round 10 (McLaren ECU seal)",
  "2018:constructor": "Force India's entry restarted from zero after round 12",
  "2020:constructor": "points penalty applied at round 5 (Racing Point brake ducts)",
};
const PENALTY_ROUND = { "1995:constructor": 2, "2000:constructor": 10, "2018:constructor": 13, "2020:constructor": 5 };

function starts(season) {
  const done = season.races.filter((r) => r.completed).map((r) => r.round);
  const n = done.length;
  return [...new Set([0, done[Math.floor(n / 2)], done[n - 3], done[n - 1]])].filter((x) => x != null);
}

test("replaying real results reproduces the official final standings", { skip: !have }, () => {
  let checked = 0;
  for (let y = 1950; y <= 2026; y++) {
    const season = load(y);
    if (!isSupported(season)) continue;
    for (const champ of ["driver", "constructor"]) {
      if (!season.standings[champ]) continue;
      for (const from of starts(season)) {
        const key = `${y}:${champ}`;
        if (KNOWN[key] && from < PENALTY_ROUND[key]) continue;
        const out = runScenario(season, champ, from, actualPicks(season, from), { adjustments: "all" });
        const got = new Map(out.rows.map((r) => [r.id, r]));
        for (const c of season.standings[champ].competitors) {
          const r = got.get(c.id);
          const where = `${y} ${champ} from round ${from}: ${c.id}`;
          assert.ok(Math.abs(r.points - c.points) < 1e-6, `${where} points ${r.points} vs ${c.points}`);
          if (!c.excluded && c.pos != null) assert.equal(r.pos, c.pos, `${where} position`);
        }
        checked++;
      }
    }
  }
  assert.ok(checked > 200, `only ${checked} replays ran`);
});

test("best-results seasons are not supported", { skip: !have }, () => {
  assert.equal(isSupported(load(1988)), false);
  assert.equal(isSupported(load(2026)), true);
});

test("a win adds 25 points and can change the leader", { skip: !have }, () => {
  const s = load(2021);
  // Before Abu Dhabi (round 22), Verstappen and Hamilton were level on 369.5.
  const base = runScenario(s, "driver", 21, {});
  const ver = base.rows.find((r) => r.id === "max-verstappen");
  const ham = base.rows.find((r) => r.id === "lewis-hamilton");
  assert.equal(ver.points, ham.points);
  const out = runScenario(s, "driver", 21, { 22: { race: { "lewis-hamilton": 1, "max-verstappen": 2 } } });
  assert.equal(out.rows[0].id, "lewis-hamilton");
  assert.equal(out.rows[0].points, ham.points + 25);
  assert.equal(out.decided?.round, 22);
});

test("2014 Abu Dhabi double points count in scenarios; stopped-race half points don't", { skip: !have }, () => {
  const s14 = load(2014);
  assert.equal(maxForRace(s14, "driver", s14.races.at(-1)), 50);
  const s21 = load(2021);
  const spa = s21.races.find((r) => r.round === 12);
  assert.equal(maxForRace(s21, "driver", spa), 26);
  assert.equal(maxForRace(s21, "driver", spa, { adjustments: "all" }), 12.5);
});

test("the fastest-lap point needs a top-ten finish", { skip: !have }, () => {
  const s = load(2023);
  const last = s.races.at(-1).round;
  const a = runScenario(s, "driver", last - 1, { [last]: { race: { "max-verstappen": 11 }, fl: "max-verstappen" } });
  const b = runScenario(s, "driver", last - 1, { [last]: { race: { "max-verstappen": 10 }, fl: "max-verstappen" } });
  const pts = (o) => o.rows.find((r) => r.id === "max-verstappen").points;
  assert.equal(pts(b) - pts(a), 2);
});

test("2026 title was already decided before the last race", { skip: !have }, () => {
  const s = load(2026);
  const out = runScenario(s, "driver", 22, {});
  assert.equal(out.decided?.leader, "kimi-antonelli");
  assert.ok(out.decided.round <= 22 && !out.decided.planned);
  assert.equal(out.rows.find((r) => r.id === "max-verstappen").chance, "out");
});

test("picks round-trip through the URL and positions stay unique", async () => {
  const { encodePicks, decodePicks, setPick } = await import("../src/lib/scenario.js");
  let p = setPick({}, 19, "race", "max-verstappen", 1);
  p = setPick(p, 19, "race", "lando-norris", 1); // takes P1 from Verstappen
  p = setPick(p, 19, "sprint", "max-verstappen", 2);
  p[19].fl = "lando-norris";
  assert.deepEqual(p[19].race, { "lando-norris": 1 });
  const s = encodePicks(p);
  assert.equal(s, "19r:lando-norris:1,19s:max-verstappen:2,19f:lando-norris");
  assert.deepEqual(decodePicks(s), p);
  assert.deepEqual(decodePicks("junk,,19x:a:1"), {});
});

test("planning past the last pick counts the unpicked races as run", { skip: !have }, () => {
  const s = load(2021);
  const picks = { 20: { race: { "lewis-hamilton": 1 } } };
  const short = runScenario(s, "driver", 19, picks);
  const long = runScenario(s, "driver", 19, picks, { through: 22 });
  assert.equal(short.endRound, 20);
  assert.deepEqual(long.rounds, [20, 21, 22]);
  assert.equal(long.maxLeft, 0);
  // Verstappen keeps a 14-point lead minus Hamilton's 25: Hamilton champion with no races left.
  assert.equal(long.rows[0].id, "lewis-hamilton");
  assert.equal(long.decided?.round, 22);
});
