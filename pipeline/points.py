"""Recompute every season's points and standings from the points-rules config.

Nothing here reads F1DB's own points: official numbers are used only by validate.py.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import duckdb

from .config import Config, DropBlock

CHAMPIONSHIPS = ("driver", "constructor")


@dataclass
class PointsRow:
    race_id: int
    season: int
    round: int
    session: str
    championship: str
    competitor_id: str
    driver_id: str | None
    constructor_id: str | None
    engine_manufacturer_id: str | None
    position_points: float = 0.0
    fastest_lap_points: float = 0.0
    shared_drive: bool = False

    @property
    def points(self) -> float:
        return self.position_points + self.fastest_lap_points


@dataclass
class Competitor:
    competitor_id: str
    driver_id: str | None = None
    constructor_id: str | None = None
    engine_manufacturer_id: str | None = None
    round_points: dict[int, float] = field(default_factory=lambda: defaultdict(float))
    # finishing positions in Grand Prix races (not sprints), for countback
    finishes: list[tuple[int, int]] = field(default_factory=list)  # (round, position)


def compute(con: duckdb.DuckDBPyConnection, cfg: Config) -> None:
    races = con.execute(
        """
        SELECT race_id, season, round, grand_prix_id, is_indy500
        FROM core.race WHERE is_completed ORDER BY season, round
        """
    ).fetchall()

    results: dict[tuple[int, str], list[dict]] = defaultdict(list)
    cols = [
        "race_id", "session", "driver_id", "constructor_id", "engine_manufacturer_id",
        "position_number", "position_text", "status_class", "shared_car",
    ]
    for row in con.execute(f"SELECT {', '.join(cols)} FROM core.result").fetchall():
        r = dict(zip(cols, row))
        results[(r["race_id"], r["session"])].append(r)

    fastest: dict[int, list[dict]] = defaultdict(list)
    for race_id, driver_id, constructor_id, engine_id in con.execute(
        """
        SELECT race_id, driver_id, constructor_id, engine_manufacturer_id
        FROM core.fastest_lap WHERE position_number = 1
        """
    ).fetchall():
        fastest[race_id].append(
            {"driver_id": driver_id, "constructor_id": constructor_id, "engine_id": engine_id}
        )

    _check_adjustments(cfg, races)

    rulings_by_session: dict[tuple[int, int, str], dict] = defaultdict(dict)
    for (season, rnd, session, driver_id, pos_text), ruling in cfg.rulings.items():
        rulings_by_session[(season, rnd, session)][(driver_id, pos_text)] = ruling
    _check_rulings(cfg, races, results)

    rows: list[PointsRow] = []
    for race_id, season, rnd, _gp, is_indy in races:
        for champ in CHAMPIONSHIPS:
            rule = cfg.rule(season, champ)
            if rule is None or (is_indy and not rule.count_indy500):
                continue
            for session in ("race", "sprint"):
                session_rows = results.get((race_id, session))
                if not session_rows:
                    continue
                scale_id = rule.race_scale if session == "race" else rule.sprint_scale
                if scale_id is None:
                    raise ValueError(f"{season} R{rnd}: sprint held but no sprint scale configured")
                adj = cfg.adjustments.get((season, rnd, session))
                adj = adj[1] if adj else None
                rows.extend(
                    _score_session(
                        race_id, season, rnd, session, champ, rule, cfg.scales[scale_id],
                        adj, session_rows, fastest.get(race_id, []),
                        rulings_by_session.get((season, rnd, session), {}),
                    )
                )

    race_id_of = {(s, r): i for i, s, r, _gp, _indy in races}
    for (season, champ), items in cfg.penalties.items():
        for rnd, cid, pts, _reason in items:
            if (season, rnd) not in race_id_of:
                raise ValueError(f"points_penalties.csv: no completed race {season} R{rnd}")
            c, e = cid.split(":") if champ == "constructor" else (None, None)
            rows.append(
                PointsRow(race_id_of[(season, rnd)], season, rnd, "penalty", champ, cid,
                          cid if champ == "driver" else None, c, e, position_points=pts)
            )

    _write_points(con, rows)
    _standings(con, cfg, rows, races, results)


def _check_adjustments(cfg: Config, races) -> None:
    by_round = {(s, r): gp for _id, s, r, gp, _i in races}
    for (season, rnd, _session), (gp, _adj) in cfg.adjustments.items():
        if by_round.get((season, rnd)) != gp:
            raise ValueError(
                f"race_adjustments.csv: {season} round {rnd} is "
                f"{by_round.get((season, rnd))!r}, not {gp!r}"
            )


def _check_rulings(cfg: Config, races, results) -> None:
    race_id_of = {(s, r): i for i, s, r, _gp, _indy in races}
    for season, rnd, session, driver_id, pos_text in cfg.rulings:
        race_id = race_id_of.get((season, rnd))
        rows = results.get((race_id, session), [])
        if not any(r["driver_id"] == driver_id and r["position_text"] == pos_text for r in rows):
            raise ValueError(
                f"result_rulings.csv: no {session} result {season} R{rnd} {driver_id} P{pos_text}"
            )


def _competitor(champ: str, driver_id: str, constructor_id: str, engine_id: str):
    if champ == "driver":
        return driver_id, driver_id, None, None
    return f"{constructor_id}:{engine_id}", None, constructor_id, engine_id


def _score_session(race_id, season, rnd, session, champ, rule, scale, adj, session_rows, fastest,
                   rulings):
    mult = adj.multiplier if adj else 1.0

    def ruling(r):
        x = rulings.get((r["driver_id"], r["position_text"]))
        return x.ruling if x else None
    out: dict[str, PointsRow] = {}

    def row_for(driver_id, constructor_id, engine_id) -> PointsRow:
        cid, d, c, e = _competitor(champ, driver_id, constructor_id, engine_id)
        if cid not in out:
            out[cid] = PointsRow(race_id, season, rnd, session, champ, cid, d, c, e)
        return out[cid]

    # Every entrant gets a row, so standings include drivers who never scored.
    for r in session_rows:
        row_for(r["driver_id"], r["constructor_id"], r["engine_manufacturer_id"])

    # Ineligible results score nothing. With "pass_down", the points-paying places are
    # re-ranked among eligible cars; with "no_pass", the places they took go unawarded.
    pass_down = any(x.ruling == "ineligible_pass_down" for x in rulings.values())
    eligible = [
        r for r in session_rows
        if r["position_number"] is not None and r["status_class"] == "Finished"
        and not (ruling(r) or "").startswith("ineligible")
    ]
    by_position: dict[int, list[dict]] = defaultdict(list)
    if pass_down:
        ranks = {p: i for i, p in enumerate(sorted({r["position_number"] for r in eligible}), 1)}
        for r in eligible:
            by_position[ranks[r["position_number"]]].append(r)
    else:
        for r in eligible:
            by_position[r["position_number"]].append(r)

    scored_teams: set[str] = set()
    for pos in sorted(by_position):
        car = by_position[pos]
        pts = scale.get(pos, 0.0) * mult
        if champ == "driver":
            shared = len(car) > 1 or any(r["shared_car"] for r in car)
            if shared and rule.shared_drive != "split":
                share = 0.0
            else:
                share = pts / len(car)
            for r in car:
                pr = row_for(r["driver_id"], r["constructor_id"], r["engine_manufacturer_id"])
                x = rulings.get((r["driver_id"], r["position_text"]))
                pr.position_points += x.points if x and x.ruling == "fixed_points" else share
                pr.shared_drive = pr.shared_drive or shared
        else:
            r = car[0]
            pr = row_for(None, r["constructor_id"], r["engine_manufacturer_id"])
            if rule.cars_scoring == "best" and pr.competitor_id in scored_teams:
                continue
            scored_teams.add(pr.competitor_id)
            shared = len(car) > 1 or any(x["shared_car"] for x in car)
            if not (shared and rule.shared_drive == "none"):
                pr.position_points += pts

    fl_points = rule.fastest_lap_points
    if adj and adj.fastest_lap is not None:
        fl_points = adj.fastest_lap
    if session == "race" and fl_points and rule.fastest_lap_rule and fastest:
        no_fl = {d for (d, _p), x in rulings.items() if x.ruling == "no_fastest_lap"}
        # tied drivers share the point
        holders = {f["driver_id"]: f for f in fastest if f["driver_id"] not in no_fl}
        if rule.fastest_lap_rule == "top10":
            best = {}
            for r in session_rows:
                if r["position_number"] is not None and r["status_class"] == "Finished":
                    best[r["driver_id"]] = min(best.get(r["driver_id"], 99), r["position_number"])
            holders = {d: f for d, f in holders.items() if best.get(d, 99) <= 10}
        for d, f in holders.items():
            pr = row_for(d, f["constructor_id"], f["engine_id"])
            pr.fastest_lap_points += fl_points / len(holders)

    return list(out.values())


def _write_points(con, rows: list[PointsRow]) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    con.execute(
        """
        CREATE OR REPLACE TABLE mart.points (
          race_id INTEGER, season INTEGER, round INTEGER, session VARCHAR,
          championship VARCHAR, competitor_id VARCHAR, driver_id VARCHAR,
          constructor_id VARCHAR, engine_manufacturer_id VARCHAR,
          position_points DOUBLE, fastest_lap_points DOUBLE, points DOUBLE,
          shared_drive BOOLEAN, counted BOOLEAN
        )
        """
    )
    con.executemany(
        "INSERT INTO mart.points VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
        [
            (
                r.race_id, r.season, r.round, r.session, r.championship, r.competitor_id,
                r.driver_id, r.constructor_id, r.engine_manufacturer_id, r.position_points,
                r.fastest_lap_points, r.points, r.shared_drive,
            )
            for r in rows
        ],
    )


def best_n_total(round_points: dict[int, float], blocks: list[DropBlock] | None,
                 up_to_round: int) -> tuple[float, set[int]]:
    """Counted total and the set of counted rounds, using rounds <= up_to_round."""
    held = {r: p for r, p in round_points.items() if r <= up_to_round}
    if not blocks:
        return sum(held.values()), set(held)
    counted: set[int] = set()
    total = 0.0
    for b in blocks:
        in_block = sorted(
            ((p, r) for r, p in held.items() if b.round_from <= r <= b.round_to),
            key=lambda x: (-x[0], x[1]),
        )
        for p, r in in_block[: b.best_n]:
            counted.add(r)
            total += p
    return total, counted


def _standings(con, cfg: Config, rows: list[PointsRow], races, results) -> None:
    race_round = {race_id: (season, rnd) for race_id, season, rnd, _gp, _i in races}

    comps: dict[tuple[int, str], dict[str, Competitor]] = defaultdict(dict)
    for r in rows:
        key = (r.season, r.championship)
        c = comps[key].get(r.competitor_id)
        if c is None:
            c = comps[key][r.competitor_id] = Competitor(
                r.competitor_id, r.driver_id, r.constructor_id, r.engine_manufacturer_id
            )
        c.round_points[r.round] += r.points

    # Countback uses Grand Prix finishing positions: points-paying ones only, or all of them,
    # per season_rules.countback. Sprints are not used.
    for (race_id, session), session_rows in results.items():
        if session != "race" or race_id not in race_round:
            continue
        season, rnd = race_round[race_id]
        for champ in CHAMPIONSHIPS:
            rule = cfg.rule(season, champ)
            if rule is None:
                continue
            max_pos = len(cfg.scales[rule.race_scale]) if rule.countback == "scoring" else 999
            seen: set[tuple[str, int]] = set()
            for r in session_rows:
                pos = r["position_number"]
                if pos is None or r["status_class"] != "Finished" or pos > max_pos:
                    continue
                cid = _competitor(champ, r["driver_id"], r["constructor_id"],
                                  r["engine_manufacturer_id"])[0]
                if (cid, pos) in seen:
                    continue
                seen.add((cid, pos))
                if cid in comps.get((season, champ), {}):
                    comps[(season, champ)][cid].finishes.append((rnd, pos))

    rounds_by_season: dict[int, list[int]] = defaultdict(list)
    for _id, season, rnd, _gp, _i in races:
        rounds_by_season[season].append(rnd)
    race_id_of = {(s, r): i for i, (s, r) in race_round.items()}

    standing_rows = []
    counted_flags = []
    for (season, champ), cs in sorted(comps.items()):
        blocks = cfg.drop_rules.get((season, champ))
        for rnd in rounds_by_season[season]:
            table = []
            for c in cs.values():
                first_round = min(c.round_points)
                if first_round > rnd:
                    continue
                total, _ = best_n_total(c.round_points, blocks, rnd)
                gross = sum(p for r, p in c.round_points.items() if r <= rnd)
                finishes = [p for r, p in c.finishes if r <= rnd]
                excluded = (season, champ, c.competitor_id) in cfg.exclusions
                table.append((c, total, gross, finishes, excluded))

            def sort_key(item):
                c, total, _gross, finishes, excluded = item
                countback = tuple(-finishes.count(p) for p in range(1, 40))
                return (excluded, -round(total, 6), countback, c.competitor_id)

            table.sort(key=sort_key)
            prev_key, prev_pos = None, 0
            for i, (c, total, gross, finishes, excluded) in enumerate(table, start=1):
                k = sort_key((c, total, gross, finishes, excluded))[:3]
                pos = prev_pos if k == prev_key else i
                prev_key, prev_pos = k, pos
                standing_rows.append(
                    (
                        season, rnd, race_id_of[(season, rnd)], champ, c.competitor_id,
                        c.driver_id, c.constructor_id, c.engine_manufacturer_id,
                        round(total, 4), round(gross, 4), None if excluded else pos,
                        "EX" if excluded else str(pos), finishes.count(1), excluded,
                    )
                )

        final_round = rounds_by_season[season][-1]
        for c in cs.values():
            _, counted = best_n_total(c.round_points, blocks, final_round)
            for r in c.round_points:
                counted_flags.append((season, champ, c.competitor_id, r, r in counted))

    con.execute(
        """
        CREATE OR REPLACE TABLE mart.standings_by_round (
          season INTEGER, round INTEGER, race_id INTEGER, championship VARCHAR,
          competitor_id VARCHAR, driver_id VARCHAR, constructor_id VARCHAR,
          engine_manufacturer_id VARCHAR, points DOUBLE, gross_points DOUBLE,
          position INTEGER, position_text VARCHAR, wins INTEGER, excluded BOOLEAN
        )
        """
    )
    con.executemany(
        "INSERT INTO mart.standings_by_round VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        standing_rows,
    )

    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE counted_flags (
          season INTEGER, championship VARCHAR, competitor_id VARCHAR, round INTEGER,
          counted BOOLEAN)
        """
    )
    con.executemany("INSERT INTO counted_flags VALUES (?,?,?,?,?)", counted_flags)
    con.execute(
        """
        UPDATE mart.points p SET counted = f.counted
        FROM counted_flags f
        WHERE p.season = f.season AND p.championship = f.championship
          AND p.competitor_id = f.competitor_id AND p.round = f.round
        """
    )
