"""Cross-check the latest round against Jolpica (warning only).

    uv run python -m pipeline.jolpica                      # latest round in data/manifest.json
    uv run python -m pipeline.jolpica --season 2026 --round 19

Compares the top 10 and every points finish of the latest round's race (and sprint, if
it had one) in data/ with the Jolpica F1 API (https://api.jolpi.ca, the Ergast
successor). Drivers are matched by car number. Differences are warnings: they never fail
the build, because Jolpica can lag behind or disagree with F1DB for a while. The check
runs in the scheduled update (pipeline.update), not in pipeline.build, so CI's comparison
of a fresh build with the committed data never depends on a third-party API.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.jolpi.ca/ergast/f1"
USER_AGENT = "f1-historical-pipeline"
TOP = 10
SESSIONS = {"race": ("results", "Results"), "sprint": ("sprint", "SprintResults")}


@dataclass
class Row:
    pos: int | None
    number: str
    code: str
    points: float


@dataclass
class Check:
    season: int
    round: int
    warnings: list[str] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)  # sessions compared without problems

    @property
    def ok(self) -> bool:
        return not self.warnings

    def lines(self) -> list[str]:
        where = f"{self.season} round {self.round}"
        if self.ok:
            return [f"Jolpica check: {where} {' and '.join(self.checked)} match (top {TOP} and points)"]
        return [f"Jolpica warning: {where} {w}" for w in self.warnings]


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def fetch(season: int, rnd: int, session: str) -> list[Row] | None:
    """Jolpica's classification, or None when it has no results for that session yet."""
    path, key = SESSIONS[session]
    races = _get(f"{API}/{season}/{rnd}/{path}.json?limit=100")["MRData"]["RaceTable"]["Races"]
    if not races or not races[0].get(key):
        return None
    return [
        Row(
            pos=int(r["position"]) if r.get("positionText", "").isdigit() else None,
            number=str(r.get("number", "")),
            code=r["Driver"].get("code") or r["Driver"]["familyName"],
            points=float(r.get("points", 0)),
        )
        for r in races[0][key]
    ]


def ours(data: Path, season: int, rnd: int) -> dict[str, list[Row]]:
    """Our classification per session, from the built parquet files."""
    pq = data / "parquet"
    rows = duckdb.connect().execute(
        f"""
        SELECT r.session, r.finish, coalesce(e.driver_number::VARCHAR, ''),
               coalesce(d.code, d.last_name), coalesce(r.points, 0)
        FROM '{pq / "mart.race_results.parquet"}' r
        LEFT JOIN '{pq / "core.entry.parquet"}' e
          ON e.race_id = r.race_id AND e.driver_id = r.driver_id AND e.constructor_id = r.constructor_id
        LEFT JOIN '{pq / "core.driver.parquet"}' d ON d.driver_id = r.driver_id
        WHERE r.season = ? AND r.round = ? AND r.session IN ('race', 'sprint')
        ORDER BY r.session, r.display_order
        """,
        [season, rnd],
    ).fetchall()
    out: dict[str, list[Row]] = {}
    for session, finish, number, code, points in rows:
        out.setdefault(session, []).append(Row(finish, number, code, float(points)))
    return out


def compare(session: str, mine: list[Row], theirs: list[Row]) -> list[str]:
    warnings = []
    top_mine = {r.pos: r for r in mine if r.pos and r.pos <= TOP}
    top_theirs = {r.pos: r for r in theirs if r.pos and r.pos <= TOP}
    for pos in range(1, TOP + 1):
        a, b = top_mine.get(pos), top_theirs.get(pos)
        if (a and a.number) != (b and b.number):
            warnings.append(
                f"{session} P{pos}: {a.code if a else 'nobody'} here, {b.code if b else 'nobody'} on Jolpica"
            )
    pts_mine = {r.number: r for r in mine}
    pts_theirs = {r.number: r for r in theirs}
    for num in sorted(set(pts_mine) | set(pts_theirs), key=lambda n: (len(n), n)):
        a, b = pts_mine.get(num), pts_theirs.get(num)
        pa, pb = (a.points if a else 0.0), (b.points if b else 0.0)
        if abs(pa - pb) > 0.05:
            warnings.append(f"{session} points for {(a or b).code} (#{num}): {pa:g} here, {pb:g} on Jolpica")
    return warnings


def check(data: Path, season: int | None = None, rnd: int | None = None) -> Check:
    if season is None or rnd is None:
        last = json.loads((data / "manifest.json").read_text())["last_race"]
        season, rnd = last["season"], last["round"]
    result = Check(season, rnd)
    mine = ours(data, season, rnd)
    for session in ("sprint", "race"):
        if session not in mine:
            continue
        try:
            theirs = fetch(season, rnd, session)
        except Exception as e:  # network or API trouble: say so, never fail
            result.warnings.append(f"{session}: couldn't read Jolpica ({type(e).__name__}: {e})")
            continue
        if theirs is None:
            result.warnings.append(f"{session}: Jolpica has no results yet")
            continue
        found = compare(session, mine[session], theirs)
        result.warnings += found
        if not found:
            result.checked.append(session)
    if not mine:
        result.warnings.append("no race results in data/ to compare")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--season", type=int)
    ap.add_argument("--round", type=int)
    args = ap.parse_args(argv)
    print("\n".join(check(args.data, args.season, args.round).lines()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
