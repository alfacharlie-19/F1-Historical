"""Compare recomputed points with F1DB's official standings, and run schema checks."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import duckdb

from .config import Config

TOL = 0.05  # F1DB stores split points rounded to 2 dp (e.g. 1.33)


@dataclass
class Report:
    seasons: dict[tuple[int, str], list[str]] = field(default_factory=lambda: defaultdict(list))
    schema_errors: list[str] = field(default_factory=list)
    known: dict[tuple[int, str], str] = field(default_factory=dict)
    # Equal points, different order: F1DB does not break ties the same way in every season.
    tie_order: list[str] = field(default_factory=list)
    known_data_issues: list[dict] = field(default_factory=list)
    checked: set[tuple[int, str]] = field(default_factory=set)

    @property
    def unexpected(self) -> dict[tuple[int, str], list[str]]:
        return {k: v for k, v in self.seasons.items() if v and k not in self.known}

    @property
    def ok(self) -> bool:
        return not self.unexpected and not self.schema_errors

    def to_dict(self) -> dict:
        def season_entry(k, msgs):
            return {
                "season": k[0],
                "championship": k[1],
                "status": "known" if k in self.known else "mismatch",
                "reason": self.known.get(k),
                "issues": msgs,
            }

        return {
            "ok": self.ok,
            "seasons_checked": len(self.checked),
            "mismatched_seasons": [
                season_entry(k, v) for k, v in sorted(self.seasons.items()) if v
            ],
            "stale_known_discrepancies": [
                {"season": k[0], "championship": k[1], "reason": r}
                for k, r in sorted(self.known.items())
                if not self.seasons.get(k)
            ],
            "tie_order_warnings": self.tie_order,
            "schema_errors": self.schema_errors,
        }


def run(con: duckdb.DuckDBPyConnection, cfg: Config) -> Report:
    rep = Report(
        known={
            (int(k["season"]), k["championship"]): k["reason"]
            for k in cfg.known_discrepancies if "championship" in k
        },
        known_data_issues=[k for k in cfg.known_discrepancies if "check" in k],
    )
    _final_standings(con, cfg, rep)
    _round_standings(con, rep)
    _race_points(con, rep)
    _schema(con, cfg, rep)
    return rep


def _final_standings(con, cfg: Config, rep: Report) -> None:
    ours = con.execute(
        """
        WITH last AS (SELECT season, max(round) AS round FROM core.race
                      WHERE is_completed GROUP BY season)
        SELECT s.season, s.championship, s.competitor_id, s.points, s.position, s.excluded
        FROM mart.standings_by_round s JOIN last USING (season, round)
        """
    ).fetchall()
    official = {
        (season, champ, cid): (pts, pos)
        for season, champ, cid, pts, pos in con.execute(
            """
            SELECT season, championship, competitor_id, points, position_number
            FROM core.official_standing WHERE round IS NULL
              AND position_text NOT IN ('EX', 'DSQ')
            """
        ).fetchall()
    }
    tied = defaultdict(int)
    for (season, champ, _cid), (pts, _pos) in official.items():
        tied[(season, champ, round(pts, 2))] += 1
    seen = set()
    for season, champ, cid, pts, pos, excluded in ours:
        key = (season, champ)
        rep.checked.add(key)
        off = official.get((season, champ, cid))
        seen.add((season, champ, cid))
        if excluded:
            if off is not None:
                rep.seasons[key].append(f"{cid}: excluded in config but ranked in official standings")
            continue
        if off is None:
            if pts > TOL:
                rep.seasons[key].append(f"final: {cid} has {pts:g} pts, not in official standings")
            continue
        off_pts, off_pos = off
        if abs(pts - off_pts) > TOL:
            rep.seasons[key].append(f"final: {cid} {pts:g} pts vs official {off_pts:g}")
        elif off_pos is not None and pos != off_pos:
            msg = f"{season} {champ}: {cid} P{pos} vs official P{off_pos} on {pts:g} pts"
            if tied[(season, champ, round(off_pts, 2))] > 1:
                rep.tie_order.append(msg)
            else:
                rep.seasons[key].append(f"final: {cid} P{pos} vs official P{off_pos}")
    for (season, champ, cid), (off_pts, _pos) in official.items():
        if (season, champ, cid) not in seen and (season, champ) in rep.checked:
            rep.seasons[(season, champ)].append(
                f"final: {cid} in official standings ({off_pts:g} pts) but not recomputed"
            )
    for season, champ in {(s, c) for s, c, _ in official} - rep.checked:
        rep.seasons[(season, champ)].append("official standings exist but no rules configured")


def _round_standings(con, rep: Report) -> None:
    rows = con.execute(
        """
        SELECT o.season, o.championship, o.round, o.competitor_id, o.points AS off_pts,
               s.points AS pts
        FROM core.official_standing o
        LEFT JOIN mart.standings_by_round s
          ON s.season = o.season AND s.round = o.round AND s.championship = o.championship
         AND s.competitor_id = o.competitor_id
        WHERE o.round IS NOT NULL
          AND (s.points IS NULL OR abs(s.points - o.points) > ?)
          AND NOT COALESCE(s.excluded, false)
        ORDER BY 1, 2, 3
        """,
        [TOL],
    ).fetchall()
    first = {}
    for season, champ, rnd, cid, off_pts, pts in rows:
        first.setdefault((season, champ, cid), (rnd, off_pts, pts))
    for (season, champ, cid), (rnd, off_pts, pts) in first.items():
        got = "missing" if pts is None else f"{pts:g}"
        rep.seasons[(season, champ)].append(
            f"by round: {cid} first differs at R{rnd}: {got} vs official {off_pts:g}"
        )


def _race_points(con, rep: Report) -> None:
    """Per-driver, per-race points vs F1DB's result rows (drivers only; diagnostic detail)."""
    rows = con.execute(
        """
        WITH official AS (
          SELECT race_id, session, driver_id, sum(official_points) AS pts
          FROM core.result GROUP BY ALL
        ), ours AS (
          SELECT race_id, session, driver_id, sum(points) AS pts
          FROM mart.points WHERE championship = 'driver' GROUP BY ALL
        )
        SELECT r.season, r.round, o.session, o.driver_id, o.pts, COALESCE(m.pts, 0)
        FROM official o JOIN core.race r USING (race_id)
        LEFT JOIN ours m USING (race_id, session, driver_id)
        WHERE abs(o.pts - COALESCE(m.pts, 0)) > ?
        ORDER BY 1, 2
        """,
        [TOL],
    ).fetchall()
    for season, rnd, session, driver, off_pts, pts in rows:
        rep.seasons[(season, "driver")].append(
            f"race: R{rnd} {session} {driver} {pts:g} pts vs F1DB result {off_pts:g}"
        )


def _schema(con, cfg: Config, rep: Report) -> None:
    known = {(k["check"], str(k["race"])) for k in rep.known_data_issues}
    race_key = {
        rid: f"{s}-{r}" for rid, s, r in con.execute(
            "SELECT race_id, season, round FROM core.race").fetchall()
    }

    def check(sql: str, label: str) -> None:
        """First column of each row must be race_id; rows listed as known data issues pass."""
        for row in con.execute(sql).fetchall():
            if (label, race_key.get(row[0])) in known:
                continue
            rep.schema_errors.append(f"{label}: {race_key.get(row[0], row[0])} {row[1:]}")

    check(
        "SELECT race_id FROM core.race WHERE season IS NULL OR round IS NULL OR date IS NULL",
        "race with null key",
    )
    check(
        """
        SELECT race_id, session FROM core.result
        WHERE driver_id IS NULL OR constructor_id IS NULL OR race_id IS NULL
        """,
        "result with null key",
    )
    # More than one winner, unless every winner shared one car.
    check(
        """
        SELECT race_id, session, count(*) FROM core.result
        WHERE position_number = 1 GROUP BY ALL
        HAVING count(*) > 1 AND NOT bool_or(shared_car)
        """,
        "more than one winner",
    )
    check(
        """
        SELECT r.race_id FROM core.race r
        WHERE r.is_completed AND r.season >= 1950 AND NOT EXISTS (
          SELECT 1 FROM core.result x WHERE x.race_id = r.race_id AND x.session = 'race'
            AND x.position_number = 1)
        """,
        "completed race with no winner",
    )
    check(
        """
        SELECT race_id, position_number, count(*) FROM core.qualifying
        WHERE position_number IS NOT NULL GROUP BY ALL HAVING count(*) > 1
        """,
        "duplicate qualifying position",
    )
    check(
        """
        SELECT race_id, session, position_number, count(*) FROM core.grid
        WHERE position_number IS NOT NULL GROUP BY ALL HAVING count(*) > 1
        """,
        "duplicate grid position",
    )
    check(
        """
        SELECT DISTINCT race_id FROM core.result x JOIN core.race r USING (race_id)
        WHERE x.session = 'sprint' AND r.season < 2021
        """,
        "sprint result before sprints existed",
    )
    # Every season with races must have rules for the championships that existed.
    for (season,) in con.execute("SELECT DISTINCT season FROM core.race").fetchall():
        if cfg.rule(season, "driver") is None:
            rep.schema_errors.append(f"no driver rules for {season}")
        if season >= 1958 and cfg.rule(season, "constructor") is None:
            rep.schema_errors.append(f"no constructor rules for {season}")
    # Sprints, fastest-lap points, drops and shared drives need config where they occur.
    for (season,) in con.execute(
        "SELECT DISTINCT season FROM core.race WHERE has_sprint"
    ).fetchall():
        if not cfg.rule(season, "driver").sprint_scale:
            rep.schema_errors.append(f"{season} has sprints but no sprint scale")
    for (season,) in con.execute(
        """
        SELECT DISTINCT r.season FROM core.result x JOIN core.race r USING (race_id)
        WHERE x.shared_car AND x.official_points > 0
        """
    ).fetchall():
        if cfg.rule(season, "driver").shared_drive != "split":
            rep.schema_errors.append(f"{season} has scoring shared drives but no split rule")
