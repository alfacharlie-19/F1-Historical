"""Checks on the site marts and JSON export. Needs an F1DB download in raw/."""

import json
from pathlib import Path

import duckdb
import pytest

from pipeline import config, core, export, marts, points
from pipeline.export import Colors

F1DB = sorted((Path(__file__).parent.parent / "raw").glob("*/f1db.db"))
needs_f1db = pytest.mark.skipif(not F1DB, reason="no F1DB download in raw/")


def test_team_colors_config_loads_and_resolves():
    colors = Colors(config.team_colors())
    assert colors.get("ferrari", 1952) == "#DC0000"
    assert colors.get("mclaren", 1988) == "#E0242B"
    # Unlisted constructors get a stable fallback colour.
    assert colors.get("no-such-team", 1990) == colors.get("no-such-team", 2000)


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect()
    cfg = config.load()
    core.build(c, F1DB[-1], cfg)
    points.compute(c, cfg)
    marts.build(c)
    return c


@needs_f1db
def test_race_results_points_match_points_mart(con):
    bad = con.execute(
        """
        SELECT count(*) FROM (
          SELECT season, driver_id, sum(points) p FROM mart.race_results GROUP BY ALL) a
        JOIN (
          SELECT season, driver_id, sum(points) p FROM mart.points
          WHERE championship = 'driver' AND session IN ('race', 'sprint') GROUP BY ALL) b
        USING (season, driver_id) WHERE abs(a.p - b.p) > 1e-6
        """
    ).fetchone()[0]
    assert bad == 0


@needs_f1db
def test_season_stats_known_values(con):
    def row(season, champ, cid):
        return con.execute(
            "SELECT wins, poles, podiums, position, champion FROM mart.season_stats "
            "WHERE season = ? AND championship = ? AND competitor_id = ?",
            [season, champ, cid],
        ).fetchone()

    assert row(1988, "driver", "ayrton-senna") == (8, 13, 11, 1, True)
    assert row(1988, "constructor", "mclaren:honda") == (15, 15, 25, 1, True)


@needs_f1db
def test_export_writes_season_and_race_files(con, tmp_path):
    export.run(con, tmp_path, {"f1db_version": "test", "built_at": "now",
                               "last_race": {"season": 2026, "round": 22}})
    site = tmp_path / "site"
    index = json.loads((site / "index.json").read_text())
    assert index["seasons"][0]["season"] == 1950
    assert len(list((site / "race").glob("*.json"))) == con.execute(
        "SELECT count(*) FROM core.race").fetchone()[0]

    s1988 = json.loads((site / "season" / "1988.json").read_text())
    assert s1988["has_drops"] and s1988["has_constructors"]
    senna = next(c for c in s1988["standings"]["driver"]["competitors"] if c["id"] == "ayrton-senna")
    assert senna["pos"] == 1 and senna["points"] == 90 and senna["gross"] == 94
    assert len(senna["results"]) == 16

    s1950 = json.loads((site / "season" / "1950.json").read_text())
    assert not s1950["has_constructors"]
