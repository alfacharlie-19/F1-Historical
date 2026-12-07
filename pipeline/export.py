"""Write the JSON files the static site reads, into data/site/.

    index.json            seasons, eras, champions and the data-as-of stamp
    season/<year>.json    races, standings by round, season stats, results matrix
    race/<year>-<rr>.json one round: circuit, race and sprint classification, title impact
    drivers.json          every driver, for the Drivers page picker
    driver/<id>.json      one driver's career: seasons, races, teammates
    constructors.json     every constructor, for the Constructors page picker
    constructor/<id>.json one constructor's history: seasons, drivers, races, names over time
    eras.json             per-season stats for every driver and constructor, for the Eras page
    alltime.json          per driver-season-constructor stats, for the All-time team filter
"""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

import duckdb

from . import config

# Used for constructors with no row in team_colors.csv: muted, distinct, readable on both
# light and dark backgrounds.
FALLBACK_COLORS = [
    "#8C6D3F", "#5B7083", "#7A4E6E", "#4F7A5A", "#9A5B3C", "#5E5A8C", "#6E7F3A", "#8A4F4F",
    "#3F7C85", "#86704A", "#6B5B95", "#4A6B8A",
]


def _rows(con: duckdb.DuckDBPyConnection, sql: str, params=None) -> list[dict]:
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _num(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    if isinstance(x, float):
        return round(x, 3)
    return x


def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    return _num(obj)


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(obj), separators=(",", ":"), default=str))


class Colors:
    def __init__(self, rows: list[dict]):
        self.by_constructor: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            self.by_constructor[r["constructor_id"]].append(r)

    def get(self, constructor_id: str, season: int) -> str:
        for r in self.by_constructor.get(constructor_id, []):
            if r["season_from"] <= season <= r["season_to"]:
                return r["hex"]
        h = int(hashlib.sha1(constructor_id.encode()).hexdigest(), 16)
        return FALLBACK_COLORS[h % len(FALLBACK_COLORS)]


def run(con: duckdb.DuckDBPyConnection, out: Path, manifest: dict) -> None:
    site = out / "site"
    if site.exists():
        shutil.rmtree(site)
    colors = Colors(config.team_colors())
    cfg = config.load()
    track_maps = config.track_maps()

    races = _rows(
        con,
        """
        SELECT r.race_id, r.season, r.round, r.date, r.time, r.grand_prix_id,
               r.grand_prix_name, r.official_name, r.laps, r.scheduled_laps, r.is_indy500,
               r.has_sprint, r.is_completed, r.era_id, r.circuit_id, c.name AS circuit,
               c.full_name AS circuit_full_name, c.place_name, c.type AS circuit_type,
               r.circuit_layout_id, coalesce(l.length, c.length) AS circuit_length,
               coalesce(l.turns, c.turns) AS circuit_turns,
               co.name AS country, lower(co.alpha2_code) AS country_code
        FROM core.race r
        JOIN core.circuit c USING (circuit_id)
        LEFT JOIN core.circuit_layout l USING (circuit_layout_id)
        LEFT JOIN core.country co ON co.country_id = c.country_id
        ORDER BY r.season, r.round
        """,
    )
    races_by_season: dict[int, list[dict]] = defaultdict(list)
    for r in races:
        races_by_season[r["season"]].append(r)

    drivers = {
        d["driver_id"]: d
        for d in _rows(
            con,
            """
            SELECT d.driver_id, d.name, d.first_name, d.last_name, d.code, d.permanent_number,
                   d.date_of_birth, d.date_of_death, co.name AS nationality,
                   lower(co.alpha2_code) AS nat
            FROM core.driver d LEFT JOIN core.country co ON co.country_id = d.nationality_country_id
            """,
        )
    }
    constructors = {c["constructor_id"]: c["name"] for c in _rows(con, "SELECT * FROM core.constructor")}
    engines = {e["engine_manufacturer_id"]: e["name"]
               for e in _rows(con, "SELECT * FROM core.engine_manufacturer")}

    results = _rows(con, "SELECT * FROM mart.race_results ORDER BY season, round, session, display_order, driver_id")
    results_by_race: dict[int, list[dict]] = defaultdict(list)
    for r in results:
        results_by_race[r["race_id"]].append(r)

    standings = _rows(con, "SELECT * FROM mart.standings_by_round ORDER BY season, round, position")
    st_by_season: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for s in standings:
        st_by_season[(s["season"], s["championship"])].append(s)

    stats = _rows(con, "SELECT * FROM mart.season_stats")
    stats_by: dict[tuple[int, str, str], dict] = {
        (s["season"], s["championship"], s["competitor_id"]): s for s in stats
    }

    eras = _rows(con, "SELECT * FROM era_map ORDER BY season_from")
    era_names = {e["era_id"]: e["name"] for e in cfg.eras}
    era_reasons = {e["era_id"]: e["boundary_reason"] for e in cfg.eras}

    def team_info(team_id: str, season: int) -> dict:
        constructor_id, _, engine_id = team_id.partition(":")
        cname = constructors.get(constructor_id, constructor_id)
        ename = engines.get(engine_id, engine_id)
        return {
            "name": cname,
            "engine": ename,
            # Show the engine only when it isn't the constructor's own (e.g. "Cooper-Climax").
            "label": cname if not engine_id or ename.lower() in cname.lower()
            or cname.lower() in ename.lower() else f"{cname}-{ename}",
            "constructor_id": constructor_id,
            "color": colors.get(constructor_id, season),
        }

    def driver_info(driver_id: str) -> dict:
        d = drivers.get(driver_id, {})
        return {"name": d.get("name", driver_id), "last": d.get("last_name"),
                "code": d.get("code"), "nat": d.get("nat")}

    season_index = []
    for season, srows in sorted(races_by_season.items()):
        completed = [r for r in srows if r["is_completed"]]
        drv_ids: set[str] = set()
        team_ids: set[str] = set()

        race_list = []
        for r in srows:
            rr = [x for x in results_by_race.get(r["race_id"], []) if x["session"] == "race"]
            winner = next((x for x in rr if x["finish"] == 1), None)
            race_list.append({
                "round": r["round"], "race_id": r["race_id"], "name": r["grand_prix_name"],
                "gp_id": r["grand_prix_id"], "date": r["date"], "circuit": r["circuit"],
                "place": r["place_name"], "country": r["country"], "cc": r["country_code"],
                "sprint": r["has_sprint"], "indy": r["is_indy500"], "completed": r["is_completed"],
                "winner": winner["driver_id"] if winner else None,
                "winner_team": winner["team_id"] if winner else None,
                **race_adjustment(season, r["round"], cfg),
            })
            if winner:
                drv_ids.add(winner["driver_id"])
                team_ids.add(winner["team_id"])

        champ_out = {}
        for champ in ("driver", "constructor"):
            rows = st_by_season.get((season, champ), [])
            if not rows:
                continue
            rounds = sorted({x["round"] for x in rows})
            last = rounds[-1]
            by_comp: dict[str, dict[int, dict]] = defaultdict(dict)
            for x in rows:
                by_comp[x["competitor_id"]][x["round"]] = x
            comps = []
            for cid, per_round in by_comp.items():
                fin = per_round.get(last)
                pts, gross, pos = [], [], []
                for rnd in rounds:
                    x = per_round.get(rnd)
                    pts.append(x["points"] if x else None)
                    gross.append(x["gross_points"] if x else None)
                    pos.append(x["position"] if x else None)
                st = stats_by.get((season, champ, cid), {})
                comp = {
                    "id": cid,
                    "pos": fin["position"] if fin else None,
                    "pos_text": fin["position_text"] if fin else None,
                    "points": fin["points"] if fin else 0,
                    "gross": fin["gross_points"] if fin else 0,
                    "excluded": bool(fin and fin["excluded"]),
                    "starts": st.get("starts", 0), "wins": st.get("wins", 0),
                    "poles": st.get("poles", 0), "podiums": st.get("podiums", 0),
                    "fastest_laps": st.get("fastest_laps", 0), "dnfs": st.get("dnfs", 0),
                    "by_round": {"points": pts, "gross": gross, "pos": pos},
                }
                if champ == "driver":
                    drv_ids.add(cid)
                    # Team and result per round, for team-change markers and the results matrix.
                    per = []
                    for r in srows:
                        if not r["is_completed"]:
                            continue
                        mine = [x for x in results_by_race.get(r["race_id"], [])
                                if x["driver_id"] == cid]
                        race_r = next((x for x in mine if x["session"] == "race"), None)
                        spr = next((x for x in mine if x["session"] == "sprint"), None)
                        if race_r:
                            team_ids.add(race_r["team_id"])
                        per.append(None if not race_r and not spr else {
                            "f": race_r["finish_text"] if race_r else None,
                            "s": race_r["status_class"] if race_r else None,
                            "t": race_r["team_id"] if race_r else None,
                            "p": sum(x["points"] for x in mine),
                            "sp": spr["finish_text"] if spr else None,
                            "q": bool(race_r and race_r["pole"]),
                            "fl": bool(race_r and race_r["fastest_lap"]),
                        })
                    comp["results"] = per
                    comp["teams"] = list(dict.fromkeys(x["t"] for x in per if x and x["t"]))
                else:
                    team_ids.add(cid)
                comps.append(comp)
            comps.sort(key=lambda c: (c["pos"] is None, c["pos"] or 0, -c["points"]))
            champ_out[champ] = {"rounds": rounds, "competitors": comps}

        has_drops = any(
            abs((c["points"] or 0) - (c["gross"] or 0)) > 1e-9
            for c in champ_out.get("driver", {}).get("competitors", [])
        )
        era_id = srows[0]["era_id"]
        _write(site / "season" / f"{season}.json", {
            "season": season, "era": era_id, "era_name": era_names.get(era_id),
            "rounds_total": len(srows), "completed": len(completed),
            "has_constructors": "constructor" in champ_out, "has_drops": has_drops,
            "races": race_list,
            "drivers": {d: driver_info(d) for d in sorted(drv_ids)},
            "teams": {t: team_info(t, season) for t in sorted(team_ids)},
            "standings": champ_out,
            "rules": scoring_rules(season, cfg),
        })

        def leader(champ):
            comps = champ_out.get(champ, {}).get("competitors", [])
            return comps[0]["id"] if comps and comps[0]["pos"] == 1 else None

        done = len(completed) == len(srows)
        dl, cl = leader("driver"), leader("constructor")
        season_index.append({
            "season": season, "era": era_id, "rounds": len(srows), "completed": len(completed),
            "has_constructors": "constructor" in champ_out,
            "scenario": scoring_rules(season, cfg)["supported"],
            "champion_driver": ({"id": dl, **driver_info(dl)} if dl and done else None),
            "champion_team": ({"id": cl, **team_info(cl, season)} if cl and done else None),
        })

        # Race files.
        for i, r in enumerate(srows):
            res = results_by_race.get(r["race_id"], [])
            race_drv = {x["driver_id"] for x in res}
            race_team = {x["team_id"] for x in res}

            def rowify(x):
                return {k: x[k] for k in (
                    "driver_id", "team_id", "display_order", "finish", "finish_text",
                    "status_class", "reason_retired", "laps", "time_millis", "gap_millis",
                    "gap_laps", "qualifying", "grid", "grid_text", "pit_lane_start", "pole",
                    "fastest_lap", "points", "shared_car")}

            def title_impact(champ, ids):
                """Top 10 of a championship after this round, with where they stood before it."""
                out = []
                rows = st_by_season.get((season, champ), [])
                after = {x["competitor_id"]: x for x in rows if x["round"] == r["round"]}
                before = {x["competitor_id"]: x for x in rows if x["round"] == r["round"] - 1}
                for cid, a in sorted(after.items(), key=lambda kv: kv[1]["position"] or 999)[:10]:
                    b = before.get(cid)
                    out.append({"id": cid, "pos": a["position"], "points": a["points"],
                                "pos_before": b["position"] if b else None,
                                "points_before": b["points"] if b else 0})
                    ids.add(cid)
                return out

            impact = title_impact("driver", race_drv)
            impact_teams = title_impact("constructor", race_team)

            _write(site / "race" / f"{season}-{r['round']:02d}.json", {
                "season": season, "round": r["round"], "rounds_total": len(srows),
                "name": r["grand_prix_name"], "official_name": r["official_name"],
                "date": r["date"], "time": r["time"], "laps": r["laps"],
                "scheduled_laps": r["scheduled_laps"], "sprint": r["has_sprint"],
                "indy": r["is_indy500"], "completed": r["is_completed"],
                "circuit": {"id": r["circuit_id"], "name": r["circuit"],
                            "full_name": r["circuit_full_name"], "place": r["place_name"],
                            "country": r["country"], "cc": r["country_code"],
                            "type": r["circuit_type"], "length_km": r["circuit_length"],
                            "turns": r["circuit_turns"], "layout": r["circuit_layout_id"]},
                "map": track_map(track_maps, r["circuit_layout_id"]),
                "prev": srows[i - 1]["round"] if i > 0 else None,
                "next": srows[i + 1]["round"] if i + 1 < len(srows) else None,
                "results": {
                    "race": [rowify(x) for x in res if x["session"] == "race"],
                    "sprint": [rowify(x) for x in res if x["session"] == "sprint"],
                },
                "impact": impact,
                "impact_teams": impact_teams,
                "drivers": {d: driver_info(d) for d in sorted(race_drv)},
                "teams": {t: team_info(t, season) for t in sorted(race_team)},
            })

    export_drivers(con, site, races, results, st_by_season, stats_by, drivers, team_info,
                   driver_info)
    export_constructors(con, site, races, results, st_by_season, stats_by, team_info,
                        driver_info)
    export_eras(con, site, races, results, stats_by, colors, driver_info)
    export_alltime(site, results, stats_by, colors)

    current = max(races_by_season)
    upcoming = next((r for r in races_by_season[current] if not r["is_completed"]), None)
    _write(site / "index.json", {
        "f1db_version": manifest["f1db_version"],
        "last_race": manifest["last_race"],
        "built_at": manifest["built_at"],
        "current_season": current,
        "next_race": ({"season": current, "round": upcoming["round"],
                       "name": upcoming["grand_prix_name"], "date": upcoming["date"],
                       "circuit": upcoming["circuit"], "cc": upcoming["country_code"],
                       "sprint": upcoming["has_sprint"]} if upcoming else None),
        "eras": [{"id": e["era_id"], "name": era_names.get(e["era_id"]),
                  "from": e["season_from"], "to": min(e["season_to"], current),
                  "reason": era_reasons.get(e["era_id"])} for e in eras],
        "seasons": season_index,
    })


def track_map(maps: dict[str, dict], layout_id: str | None) -> dict | None:
    """The outline for a race's layout, as the Race page draws it, or None."""
    m = maps.get(layout_id)
    if m is None:
        return None
    return {k: m[k] for k in ("source", "view", "d", "start", "dir") if k in m}


def points_system(season: int) -> str:
    """Short description of the drivers' scoring in a season, e.g. "25-18-15-12-10-8-6-4-2-1,
    sprints, fastest lap". Two seasons with the same text scored the same way."""
    cfg = config.load()
    rule = cfg.rule(season, "driver")
    if not rule:
        return ""
    scale = cfg.scales[rule.race_scale]
    parts = ["-".join(_fmt(scale[p]) for p in sorted(scale))]
    if rule.sprint_scale:
        parts.append("sprints")
    if rule.fastest_lap_points:
        parts.append("fastest lap")
    blocks = cfg.drop_rules.get((season, "driver"))
    if blocks:
        parts.append(" + ".join(f"best {b.best_n}" for b in blocks) + " results count")
    return ", ".join(parts)


def scoring_rules(season: int, cfg: config.Config | None = None) -> dict:
    """How points are scored in a season, for the scenario planner: points tables by
    position, fastest-lap and countback rules per championship. `supported` is false where
    the planner can't model the season (best-results-count seasons, best-car-only scoring)."""
    cfg = cfg or config.load()
    out: dict = {"supported": True}
    for champ in ("driver", "constructor"):
        rule = cfg.rule(season, champ)
        if not rule:
            continue

        def table(scale_id):
            scale = cfg.scales[scale_id]
            return [scale.get(p, 0) for p in range(1, max(scale) + 1)]

        out[champ] = {
            "race": table(rule.race_scale),
            "sprint": table(rule.sprint_scale) if rule.sprint_scale else None,
            "fastest_lap": rule.fastest_lap_points,
            "fastest_lap_rule": rule.fastest_lap_rule,
            "countback": rule.countback,
        }
        if cfg.drop_rules.get((season, champ)) or rule.cars_scoring != "all":
            out["supported"] = False
    if "driver" not in out:
        out["supported"] = False
    return out


def race_adjustment(season: int, rnd: int, cfg: config.Config | None = None) -> dict:
    """Points multiplier and fastest-lap override for a race, when config sets one
    (e.g. 2014 Abu Dhabi double points, half points for stopped races)."""
    hit = (cfg or config.load()).adjustments.get((season, rnd, "race"))
    if not hit:
        return {}
    adj = hit[1]
    return {"adjust": {"multiplier": adj.multiplier, "fastest_lap": adj.fastest_lap,
                       "reason": adj.reason}}


def _fmt(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else str(x)


def export_drivers(con, site: Path, races, results, st_by_season, stats_by, drivers,
                   team_info, driver_info) -> None:
    race_by_id = {r["race_id"]: r for r in races}
    systems = {s: points_system(s) for s in sorted({r["season"] for r in races})}

    by_driver: dict[str, list[dict]] = defaultdict(list)
    race_rows: dict[int, list[dict]] = defaultdict(list)  # race_id -> race-session rows
    sprint_by: dict[tuple[int, str], dict] = {}
    for x in results:
        if x["session"] == "race":
            by_driver[x["driver_id"]].append(x)
            race_rows[x["race_id"]].append(x)
        elif x["session"] == "sprint":
            sprint_by[(x["race_id"], x["driver_id"])] = x

    # Drivers' championship points each team's drivers scored in a season (races + sprints),
    # for "share of team points". Sprint points go to the team the driver raced for that weekend.
    team_of: dict[tuple[int, str], str] = {(x["race_id"], x["driver_id"]): x["team_id"]
                                           for x in results if x["session"] == "race"}
    team_pts: dict[tuple[int, str], float] = defaultdict(float)
    drv_team_pts: dict[tuple[int, str, str], float] = defaultdict(float)
    for x in results:
        t = team_of.get((x["race_id"], x["driver_id"]), x["team_id"])
        team_pts[(x["season"], t)] += x["points"] or 0
        drv_team_pts[(x["season"], x["driver_id"], t)] += x["points"] or 0

    by_round: dict[tuple[int, str], dict] = {}
    for (season, champ), rows in st_by_season.items():
        if champ != "driver":
            continue
        rounds = sorted({x["round"] for x in rows})
        per: dict[str, dict[int, dict]] = defaultdict(dict)
        for x in rows:
            per[x["competitor_id"]][x["round"]] = x
        for cid, m in per.items():
            by_round[(season, cid)] = {
                "rounds": rounds,
                "points": [m[r]["points"] if r in m else None for r in rounds],
                "gross": [m[r]["gross_points"] if r in m else None for r in rounds],
            }

    complete = {s for s in systems if all(r["is_completed"] for r in races if r["season"] == s)}
    index = []
    for did, rows in by_driver.items():
        rows.sort(key=lambda x: (x["season"], x["round"]))
        info = drivers.get(did, {})
        seasons_out = []
        mates: set[str] = set()
        race_out = []
        for x in rows:
            rc = race_by_id[x["race_id"]]
            spr = sprint_by.get((x["race_id"], did))
            m = [y for y in race_rows[x["race_id"]] if y["team_id"] == x["team_id"]
                 and y["driver_id"] != did]
            mates.update(y["driver_id"] for y in m)
            race_out.append({
                "y": x["season"], "r": x["round"], "name": rc["grand_prix_name"],
                "cc": rc["country_code"], "t": x["team_id"], "q": x["qualifying"],
                "g": x["grid"], "pl": x["pit_lane_start"] or None, "f": x["finish"],
                "ft": x["finish_text"], "s": x["status_class"], "why": x["reason_retired"],
                "p": (x["points"] or 0) + ((spr or {}).get("points") or 0),
                "sp": spr["finish_text"] if spr else None,
                "pole": x["pole"] or None, "fl": x["fastest_lap"] or None,
                "sh": x["shared_car"] or None,
                "m": [{"id": y["driver_id"], "q": y["qualifying"], "f": y["finish"],
                       "s": y["status_class"],
                       "p": (y["points"] or 0) + ((sprint_by.get((x["race_id"], y["driver_id"]))
                                                   or {}).get("points") or 0)}
                      for y in m],
            })
        for season in sorted({x["season"] for x in rows}):
            st = stats_by.get((season, "driver", did), {})
            srows = [x for x in rows if x["season"] == season]
            teams = list(dict.fromkeys(x["team_id"] for x in srows))
            mine = sum(drv_team_pts[(season, did, t)] for t in teams)
            total = sum(team_pts[(season, t)] for t in teams)
            seasons_out.append({
                "season": season,
                "teams": [{"id": t, **team_info(t, season)} for t in teams],
                "pos": st.get("position"), "pos_text": st.get("position_text"),
                "points": st.get("points") or 0, "gross": st.get("gross_points") or 0,
                "starts": st.get("starts", 0), "wins": st.get("wins", 0),
                "poles": st.get("poles", 0), "podiums": st.get("podiums", 0),
                "fastest_laps": st.get("fastest_laps", 0), "dnfs": st.get("dnfs", 0),
                "champion": bool(st.get("champion")), "excluded": bool(st.get("excluded")),
                "complete": season in complete,
                "team_points": total, "own_team_points": mine,
                "system": systems.get(season, ""),
                "by_round": by_round.get((season, did)),
            })
        career = {k: sum(s[k] for s in seasons_out)
                  for k in ("starts", "wins", "poles", "podiums", "fastest_laps", "dnfs")}
        career["points"] = sum(s["points"] for s in seasons_out)
        career["titles"] = sum(s["champion"] for s in seasons_out)
        career["entries"] = len(rows)
        fins = [x["finish"] for x in rows if x["finish"]]
        career["best_finish"] = min(fins) if fins else None
        dob, dod = info.get("date_of_birth"), info.get("date_of_death")
        out = {
            "id": did, **driver_info(did), "first": info.get("first_name"),
            "number": info.get("permanent_number"), "nationality": info.get("nationality"),
            "born": str(dob) if dob else None, "died": str(dod) if dod else None,
            "career": career, "seasons": seasons_out, "races": race_out,
            "drivers": {m: driver_info(m) for m in sorted(mates)},
        }
        _write(site / "driver" / f"{did}.json", out)
        index.append({
            "id": did, "name": out["name"], "nat": out["nat"],
            "from": seasons_out[0]["season"], "to": seasons_out[-1]["season"],
            "starts": career["starts"], "wins": career["wins"], "titles": career["titles"],
        })

    index.sort(key=lambda d: (d["name"] or "").lower())
    cur = max(systems)
    lead = next((x for x in sorted(st_by_season.get((cur, "driver"), []),
                                   key=lambda x: (-x["round"], x["position"] or 999))), None)
    _write(site / "drivers.json", {"default": lead["competitor_id"] if lead else index[0]["id"],
                                   "drivers": index})


def export_constructors(con, site: Path, races, results, st_by_season, stats_by, team_info,
                        driver_info) -> None:
    """One file per constructor (all its engines together), plus constructors.json.

    Constructors' championship entries are per constructor and engine, so a season can hold
    several (Cooper-Climax and Cooper-Maserati); the season's position is the best of them.
    Points per driver are drivers' championship points scored in this constructor's cars,
    sprints included, which exist for every season (the constructors' title started in 1958).
    """
    race_by_id = {r["race_id"]: r for r in races}
    complete = {s for s in {r["season"] for r in races}
                if all(r["is_completed"] for r in races if r["season"] == s)}
    info = {c["constructor_id"]: c for c in _rows(
        con,
        """
        SELECT c.constructor_id, c.name, c.full_name, co.name AS country,
               lower(co.alpha2_code) AS cc
        FROM core.constructor c LEFT JOIN core.country co ON co.country_id = c.country_id
        """,
    )}
    chron: dict[str, list[dict]] = defaultdict(list)
    for x in _rows(con, "SELECT * FROM core.constructor_chronology ORDER BY constructor_id, seq"):
        chron[x["constructor_id"]].append(x)

    # Sprint points go to the constructor the driver raced for that weekend.
    con_of = {(x["race_id"], x["driver_id"]): x["constructor_id"]
              for x in results if x["session"] == "race"}
    sprint_by = {(x["race_id"], x["driver_id"]): x for x in results if x["session"] == "sprint"}
    rows_by: dict[str, list[dict]] = defaultdict(list)
    for x in results:
        if x["session"] == "race":
            rows_by[x["constructor_id"]].append(x)

    # Drivers' champions, credited to the constructor they raced most for that season.
    champ_team: dict[int, tuple[str, str]] = {}
    for (season, champ, cid), st in stats_by.items():
        if champ == "driver" and st.get("champion"):
            n: dict[str, int] = defaultdict(int)
            for x in results:
                if x["season"] == season and x["driver_id"] == cid and x["session"] == "race":
                    n[x["constructor_id"]] += 1
            if n:
                champ_team[season] = (cid, max(n, key=lambda k: (n[k], k)))

    # Constructors' championship entries per season and constructor.
    entries: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for (season, champ, tid), st in stats_by.items():
        if champ == "constructor":
            entries[(season, tid.partition(":")[0])].append({"team_id": tid, **st})

    index = []
    for cid, rows in rows_by.items():
        rows.sort(key=lambda x: (x["season"], x["round"], x["display_order"] or 0))
        seasons_out = []
        drv_all: dict[str, dict] = {}
        for season in sorted({x["season"] for x in rows}):
            srows = [x for x in rows if x["season"] == season]
            teams = list(dict.fromkeys(x["team_id"] for x in srows))
            by_drv: dict[str, dict] = {}
            for x in srows:
                d = by_drv.setdefault(x["driver_id"], {"id": x["driver_id"], "races": 0, "points": 0,
                                                       "wins": 0, "podiums": 0, "best": None})
                if x["status_class"] not in ("DNQ", "DNP", "DNS"):
                    d["races"] += 1
                spr = sprint_by.get((x["race_id"], x["driver_id"]))
                d["points"] += (x["points"] or 0) + ((spr or {}).get("points") or 0)
                if x["finish"]:
                    d["wins"] += x["finish"] == 1
                    d["podiums"] += x["finish"] <= 3
                    d["best"] = min(d["best"] or 99, x["finish"])
            drivers_out = sorted(by_drv.values(), key=lambda d: (-d["points"], -d["races"], d["id"]))
            for d in drivers_out:
                a = drv_all.setdefault(d["id"], {"id": d["id"], "seasons": [], "races": 0,
                                                 "points": 0, "wins": 0, "podiums": 0, "titles": 0})
                a["seasons"].append(season)
                for k in ("races", "points", "wins", "podiums"):
                    a[k] += d[k]
            started_races = {x["race_id"] for x in srows if x["status_class"] not in ("DNQ", "DNP", "DNS")}
            wins = {x["race_id"] for x in srows if x["finish"] == 1}
            ents = sorted(entries.get((season, cid), []),
                          key=lambda e: (e.get("position") is None, e.get("position") or 0,
                                         e["team_id"]))
            best = ents[0] if ents else None
            ct = champ_team.get(season)
            dchamp = ct[0] if ct and ct[1] == cid and season in complete else None
            if dchamp:
                drv_all[dchamp]["titles"] += 1
            one_two = sum(
                1 for rid in wins
                if any(y["finish"] == 2 for y in srows if y["race_id"] == rid))
            seasons_out.append({
                "season": season,
                "teams": [{"id": t, **team_info(t, season)} for t in teams],
                "entries": [{"id": e["team_id"], "label": team_info(e["team_id"], season)["label"],
                             "pos": e.get("position"), "points": e.get("points") or 0}
                            for e in ents],
                "pos": best.get("position") if best else None,
                "cpoints": best.get("points") or 0 if best else None,
                "champion": bool(best and best.get("champion")),
                "excluded": bool(best and best.get("excluded")),
                "driver_champion": dchamp,
                "complete": season in complete,
                "rounds": sum(1 for r in races if r["season"] == season),
                "races": len(started_races),
                "wins": len(wins),
                "one_twos": one_two,
                "poles": len({x["race_id"] for x in srows if x["pole"]}),
                "podiums": sum(1 for x in srows if x["finish"] and x["finish"] <= 3),
                "fastest_laps": len({x["race_id"] for x in srows if x["fastest_lap"]}),
                "points": sum(d["points"] for d in drivers_out),
                "drivers": drivers_out,
            })

        by_race: dict[int, list[dict]] = defaultdict(list)
        for x in rows:
            by_race[x["race_id"]].append(x)
        race_out = []
        for rid, xs in by_race.items():
            rc = race_by_id[rid]
            race_out.append({
                "y": rc["season"], "r": rc["round"], "name": rc["grand_prix_name"],
                "cc": rc["country_code"],
                "c": [{"d": x["driver_id"], "t": x["team_id"], "q": x["qualifying"],
                       "g": x["grid"], "pl": x["pit_lane_start"] or None, "f": x["finish"],
                       "s": x["status_class"], "why": x["reason_retired"],
                       "p": (x["points"] or 0) + ((sprint_by.get((rid, x["driver_id"])) or {})
                                                  .get("points") or 0),
                       "sp": (sprint_by.get((rid, x["driver_id"])) or {}).get("finish_text"),
                       "pole": x["pole"] or None, "fl": x["fastest_lap"] or None,
                       "sh": x["shared_car"] or None}
                      for x in xs],
            })
        race_out.sort(key=lambda r: (r["y"], r["r"]))

        career = {k: sum(s[k] for s in seasons_out)
                  for k in ("races", "wins", "one_twos", "poles", "podiums", "fastest_laps", "points")}
        career["titles"] = sum(s["champion"] for s in seasons_out)
        career["driver_titles"] = sum(bool(s["driver_champion"]) for s in seasons_out)
        career["seasons"] = len(seasons_out)

        # Names over time: F1DB's chronology lists every constructor in the lineage with
        # its years. Consecutive spells under the same name stay separate (Sauber, BMW
        # Sauber, Sauber).
        lineage = [{"id": x["other_constructor_id"],
                    "name": info.get(x["other_constructor_id"], {}).get("name", x["other_constructor_id"]),
                    "from": x["year_from"], "to": x["year_to"],
                    "color": team_info(x["other_constructor_id"],
                                       x["year_to"] or x["year_from"])["color"]}
                   for x in chron.get(cid, [])]

        c = info.get(cid, {})
        out = {
            "id": cid, "name": c.get("name", cid), "full_name": c.get("full_name"),
            "country": c.get("country"), "cc": c.get("cc"),
            "career": career, "seasons": seasons_out, "races": race_out,
            "lineage": lineage,
            "driver_totals": sorted(drv_all.values(),
                                    key=lambda d: (-d["titles"], -d["wins"], -d["points"], -d["races"])),
            "drivers": {d: driver_info(d) for d in sorted(drv_all)},
        }
        _write(site / "constructor" / f"{cid}.json", out)
        index.append({
            "id": cid, "name": out["name"], "cc": out["cc"],
            "from": seasons_out[0]["season"], "to": seasons_out[-1]["season"],
            "races": career["races"], "wins": career["wins"], "titles": career["titles"],
        })

    index.sort(key=lambda d: d["name"].lower())
    cur = max(r["season"] for r in races)
    lead = next((x for x in sorted(st_by_season.get((cur, "constructor"), []),
                                   key=lambda x: (-x["round"], x["position"] or 999))), None)
    _write(site / "constructors.json", {
        "default": lead["competitor_id"].partition(":")[0] if lead else index[0]["id"],
        "constructors": index,
    })


def export_eras(con, site: Path, races, results, stats_by, colors, driver_info) -> None:
    """eras.json: one row per driver-season and per constructor-season, so the Eras page can
    sum any range of years in the browser. Grands Prix only (no sprints); a start excludes
    DNQ, DNP and DNS. Constructors are grouped by constructor, all engines together.

    Driver rows:      y season, id, team (constructor raced most), st starts, w wins, p poles,
                      pd podiums, fl fastest laps, pos final (or current) position, ch champion
    Constructor rows: y, id, st races started, w races won, p poles, pd podium finishes,
                      pr races with a podium, one one-two finishes, pos best constructors'
                      championship position, ch constructors' champion
    """
    started = lambda x: x["status_class"] not in ("DNQ", "DNP", "DNS")
    rr = [x for x in results if x["session"] == "race"]

    drv: dict[tuple[int, str], dict] = {}
    team_n: dict[tuple[int, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    con_rows: dict[tuple[int, str], dict] = {}
    by_race_con: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for x in rr:
        key = (x["season"], x["driver_id"])
        team_n[key][x["constructor_id"]] += 1
        by_race_con[(x["race_id"], x["constructor_id"])].append(x)
    for (season, champ, cid), st in stats_by.items():
        if champ == "driver":
            drv[(season, cid)] = {
                "y": season, "id": cid, "st": st.get("starts", 0), "w": st.get("wins", 0),
                "p": st.get("poles", 0), "pd": st.get("podiums", 0),
                "fl": st.get("fastest_laps", 0), "pos": st.get("position"),
                "ch": 1 if st.get("champion") else 0,
            }
    for key, d in drv.items():
        n = team_n.get(key)
        if n:
            team = max(n, key=lambda k: (n[k], k))
            d["team"] = team
            d["c"] = colors.get(team, key[0])

    season_of = {r["race_id"]: r["season"] for r in races}
    for (rid, cid), xs in by_race_con.items():
        season = season_of[rid]
        c = con_rows.setdefault((season, cid), {
            "y": season, "id": cid, "st": 0, "w": 0, "p": 0, "pd": 0, "pr": 0, "one": 0,
            "pos": None, "ch": 0, "c": colors.get(cid, season)})
        fins = {x["finish"] for x in xs if x["finish"]}
        c["st"] += any(started(x) for x in xs)
        c["w"] += 1 in fins
        c["one"] += 1 in fins and 2 in fins
        c["p"] += any(x["pole"] for x in xs)
        c["pd"] += sum(1 for f in fins if f <= 3)
        c["pr"] += any(f <= 3 for f in fins)
    for (season, champ, tid), st in stats_by.items():
        if champ != "constructor":
            continue
        c = con_rows.get((season, tid.partition(":")[0]))
        if not c:
            continue
        if st.get("position") and (c["pos"] is None or st["position"] < c["pos"]):
            c["pos"] = st["position"]
        if st.get("champion"):
            c["ch"] = 1

    names = {c["constructor_id"]: {"name": c["name"], "cc": c["cc"]} for c in _rows(
        con,
        """
        SELECT c.constructor_id, c.name, lower(co.alpha2_code) AS cc
        FROM core.constructor c LEFT JOIN core.country co ON co.country_id = c.country_id
        """,
    )}
    d_rows = sorted(drv.values(), key=lambda d: (d["y"], d["pos"] or 999, d["id"]))
    c_rows = sorted(con_rows.values(), key=lambda c: (c["y"], c["pos"] or 999, -c["w"], c["id"]))
    _write(site / "eras.json", {
        "drivers": {d: {k: v for k, v in driver_info(d).items() if k in ("name", "last", "nat")}
                    for d in sorted({x["id"] for x in d_rows})},
        "constructors": {c: names.get(c, {"name": c, "cc": None})
                         for c in sorted({x["id"] for x in c_rows})},
        "driver_seasons": d_rows,
        "constructor_seasons": c_rows,
    })


def export_alltime(site: Path, results, stats_by, colors) -> None:
    """alltime.json: one row per driver per constructor per season, so the All-time page can
    filter a driver's record to one team. Same counting rules as eras.json (Grands Prix only,
    a start excludes DNQ, DNP and DNS). A title goes to the constructor the champion raced
    most that season, matching eras.json's `team`.

    Rows: y season, id driver, t constructor, st starts, w wins, p poles, pd podiums,
          fl fastest laps, ch champion with this team, c team colour. Counts are distinct
          races, so a driver who shared cars of two teams in one race has a start with each.
    """
    # Sets of race ids, because a 1950s driver could share several cars in one race.
    races_by: dict[tuple[int, str, str], dict[str, set]] = defaultdict(lambda: defaultdict(set))
    entries: dict[tuple[int, str, str], int] = defaultdict(int)
    for x in results:
        if x["session"] != "race":
            continue
        key = (x["season"], x["driver_id"], x["constructor_id"])
        entries[key] += 1
        rid = x["race_id"]
        if x["status_class"] not in ("DNQ", "DNP", "DNS"):
            races_by[key]["st"].add(rid)
        if x["finish"] == 1:
            races_by[key]["w"].add(rid)
        if x["finish"] and x["finish"] <= 3:
            races_by[key]["pd"].add(rid)
        if x["pole"]:
            races_by[key]["p"].add(rid)
        if x["fastest_lap"]:
            races_by[key]["fl"].add(rid)
    rows = {key: {"y": key[0], "id": key[1], "t": key[2],
                  **{k: len(races_by[key][k]) for k in ("st", "w", "p", "pd", "fl")},
                  "ch": 0, "c": colors.get(key[2], key[0])} for key in entries}
    by_driver_season: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for r in rows.values():
        by_driver_season[(r["y"], r["id"])].append(r)
    for (season, champ, did), st in stats_by.items():
        if champ == "driver" and st.get("champion") and (season, did) in by_driver_season:
            main = max(by_driver_season[(season, did)],
                       key=lambda r: (entries[(r["y"], r["id"], r["t"])], r["t"]))
            main["ch"] = 1
    out = sorted((r for r in rows.values() if r["st"] or r["w"] or r["p"]),
                 key=lambda r: (r["y"], r["id"], r["t"]))
    _write(site / "alltime.json", {"driver_team_seasons": out})
