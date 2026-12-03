from pathlib import Path

import pytest

from pipeline import config
from pipeline.config import Adjustment, DropBlock, Ruling, SeasonRule
from pipeline.points import _score_session, best_n_total

CFG = config.load()


def rule(**kw):
    base = dict(
        championship="driver", race_scale="s2010", sprint_scale=None, fastest_lap_points=0,
        fastest_lap_rule=None, shared_drive="none", cars_scoring="all", count_indy500=True,
        countback="all",
    )
    base.update(kw)
    return SeasonRule(**base)


def res(driver, pos, team="t", engine="e", shared=False, status=None):
    return {
        "driver_id": driver, "constructor_id": team, "engine_manufacturer_id": engine,
        "position_number": pos if isinstance(pos, int) else None,
        "position_text": str(pos), "status_class": status or ("Finished" if isinstance(pos, int) else pos),
        "shared_car": shared,
    }


def score(rows, champ="driver", r=None, scale="s2010", adj=None, fastest=(), rulings=None):
    out = _score_session(
        1, 2000, 1, "race", champ, r or rule(championship=champ), CFG.scales[scale], adj,
        rows, list(fastest), rulings or {},
    )
    return {p.competitor_id: p.points for p in out}


def test_basic_scale_and_dnf():
    pts = score([res("a", 1), res("b", 2), res("c", "DNF")])
    assert pts == {"a": 25, "b": 18, "c": 0}


def test_shared_drive_split_before_1958():
    r = rule(race_scale="s1950", shared_drive="split")
    pts = score([res("a", 1), res("b", 2, shared=True), res("c", 2, shared=True),
                 res("d", 2, shared=True)], r=r, scale="s1950")
    assert pts["b"] == pytest.approx(2)  # 6 points split three ways


def test_shared_drive_scores_nothing_from_1958():
    r = rule(race_scale="s1950", shared_drive="none")
    pts = score([res("a", 1), res("b", 2, shared=True), res("c", 2, shared=True)],
                r=r, scale="s1950")
    assert pts["b"] == 0 and pts["c"] == 0


def test_fastest_lap_tie_split():
    r = rule(race_scale="s1950", fastest_lap_points=1, fastest_lap_rule="any")
    fl = [{"driver_id": d, "constructor_id": "t", "engine_id": "e"} for d in "abc"]
    pts = score([res("a", 1), res("b", 2), res("c", "DNF")], r=r, scale="s1950", fastest=fl)
    assert pts["c"] == pytest.approx(1 / 3)
    assert pts["a"] == pytest.approx(8 + 1 / 3)


def test_fastest_lap_top10_only():
    r = rule(fastest_lap_points=1, fastest_lap_rule="top10")
    fl = [{"driver_id": "k", "constructor_id": "t", "engine_id": "e"}]
    rows = [res(chr(97 + i), i + 1) for i in range(10)] + [res("k", 11)]
    assert score(rows, r=r, fastest=fl)["k"] == 0


def test_constructor_best_car_only():
    r = rule(championship="constructor", race_scale="s1961", cars_scoring="best")
    rows = [res("a", 1, team="x"), res("b", 2, team="x"), res("c", 3, team="y")]
    pts = score(rows, champ="constructor", r=r, scale="s1961")
    assert pts == {"x:e": 9, "y:e": 4}  # x's second car scores nothing and nothing passes down


def test_half_points():
    pts = score([res("a", 1)], adj=Adjustment(0.5, None, ""))
    assert pts["a"] == 12.5


def test_ineligible_pass_down_and_no_pass():
    rows = [res("a", 1), res("f2", 2), res("b", 3)]
    passed = score(rows, rulings={("f2", "2"): Ruling("ineligible_pass_down", None, "")})
    assert passed == {"a": 25, "f2": 0, "b": 18}
    not_passed = score(rows, rulings={("f2", "2"): Ruling("ineligible_no_pass", None, "")})
    assert not_passed == {"a": 25, "f2": 0, "b": 15}


def test_best_n_with_split_season():
    blocks = [DropBlock(1, 3, 2), DropBlock(4, 99, 1)]
    pts = {1: 9, 2: 6, 3: 4, 4: 1, 5: 9}
    total, counted = best_n_total(pts, blocks, up_to_round=5)
    assert total == 9 + 6 + 9 and counted == {1, 2, 5}
    total, _ = best_n_total(pts, blocks, up_to_round=3)
    assert total == 15


def test_config_covers_every_season():
    for season in range(1950, 2027):
        assert CFG.rule(season, "driver") is not None
        if season >= 1958:
            assert CFG.rule(season, "constructor") is not None


F1DB = sorted((Path(__file__).parent.parent / "raw").glob("*/f1db.db"))


@pytest.mark.skipif(not F1DB, reason="no F1DB download in raw/")
def test_full_build_matches_official_standings(tmp_path):
    from pipeline.build import main

    assert main(["--f1db", str(F1DB[-1]), "--out", str(tmp_path)]) == 0
