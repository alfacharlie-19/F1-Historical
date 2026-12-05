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


def test_scoring_rules_for_the_scenario_planner():
    r = export.scoring_rules(2021)
    assert r["supported"]
    assert r["driver"]["race"][:3] == [25, 18, 15] and r["driver"]["sprint"] == [3, 2, 1]
    assert r["driver"]["fastest_lap"] == 1 and r["driver"]["fastest_lap_rule"] == "top10"
    assert export.scoring_rules(2026)["driver"]["fastest_lap"] == 0
    assert not export.scoring_rules(1988)["supported"]  # best 11 results counted
    assert not export.scoring_rules(1952)["supported"]  # no constructors' title, drops
    assert export.race_adjustment(2014, 19)["adjust"]["multiplier"] == 2
    assert export.race_adjustment(2014, 18) == {}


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

    # Constructors: all engines together, titles from 1958, lineage from F1DB's chronology.
    ferrari = json.loads((site / "constructor" / "ferrari.json").read_text())
    titles = {s["season"] for s in ferrari["seasons"] if s["champion"]}
    assert {1961, 1964, 1975, 1979, 1999, 2004, 2008} <= titles
    assert not any(s["pos"] for s in ferrari["seasons"] if s["season"] < 1958)
    cooper = json.loads((site / "constructor" / "cooper.json").read_text())
    c1959 = next(s for s in cooper["seasons"] if s["season"] == 1959)
    assert c1959["pos"] == 1 and c1959["driver_champion"] == "jack-brabham"
    assert len(c1959["entries"]) > 1  # Cooper-Climax, Cooper-Maserati, ...
    mercedes = json.loads((site / "constructor" / "mercedes.json").read_text())
    assert [x["id"] for x in mercedes["lineage"]][-2:] == ["brawn", "mercedes"]
    index = json.loads((site / "constructors.json").read_text())
    assert any(x["id"] == "mclaren" for x in index["constructors"])

    # Track maps follow the layout raced that year, and so do lap length and turns.
    abu18 = json.loads((site / "race" / "2018-21.json").read_text())
    abu24 = json.loads((site / "race" / "2024-24.json").read_text())
    assert abu18["circuit"]["layout"] == "yas-marina-1" and abu18["circuit"]["turns"] == 21
    assert abu24["circuit"]["layout"] == "yas-marina-2" and abu24["circuit"]["turns"] == 16
    assert abu18["map"]["source"] == abu24["map"]["source"] == "fastf1"
    assert abu18["map"]["d"] != abu24["map"]["d"]
    assert json.loads((site / "race" / "1984-16.json").read_text())["map"]["source"] == "open"
    assert json.loads((site / "race" / "1950-01.json").read_text())["map"] is None


def test_track_maps_config_is_well_formed():
    maps = config.track_maps()
    assert maps, "config/track_maps.json is missing or empty"
    for lid, m in maps.items():
        w, h = m["view"]
        assert max(w, h) == 1000 and min(w, h) > 0, lid
        assert m["d"].startswith("M") and m["d"].endswith("Z"), lid
        assert ("start" in m) == (m["source"] == "fastf1"), lid


@needs_f1db
def test_every_layout_raced_since_2018_has_a_traced_map(con):
    maps = config.track_maps()
    raced = {r[0] for r in con.execute(
        "SELECT DISTINCT circuit_layout_id FROM core.race WHERE season >= 2018 AND is_completed"
    ).fetchall()}
    assert not raced - maps.keys()
    assert all(maps[lid]["source"] == "fastf1" for lid in raced)
    known = {r[0] for r in con.execute("SELECT circuit_layout_id FROM core.circuit_layout").fetchall()}
    assert maps.keys() <= known
