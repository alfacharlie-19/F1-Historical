"""The Jolpica cross-check, with Jolpica and the built data replaced by small made-up rows."""

from pathlib import Path

from pipeline import jolpica, update
from pipeline.jolpica import Row

PTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]


def grid() -> list[Row]:
    return [Row(i + 1, str(i + 1), f"D{i + 1:02}", PTS[i] if i < 10 else 0) for i in range(12)]


def test_identical_results_match():
    assert jolpica.compare("race", grid(), grid()) == []


def test_swapped_places_and_points_are_reported():
    theirs = grid()
    theirs[1], theirs[2] = Row(2, "3", "D03", 18), Row(3, "2", "D02", 15)
    found = jolpica.compare("race", grid(), theirs)
    assert "race P2: D02 here, D03 on Jolpica" in found
    assert "race P3: D03 here, D02 on Jolpica" in found
    assert "race points for D02 (#2): 18 here, 15 on Jolpica" in found
    assert "race points for D03 (#3): 15 here, 18 on Jolpica" in found


def test_points_outside_the_top_10_and_missing_drivers():
    theirs = grid()[:-1]  # Jolpica lacks the last driver
    theirs[10] = Row(11, "11", "D11", 1)  # and gives P11 a point
    found = jolpica.compare("race", grid(), theirs)
    assert found == ["race points for D11 (#11): 0 here, 1 on Jolpica"]


def test_unclassified_drivers_are_left_out_of_the_top_10():
    mine = grid()
    mine[9] = Row(None, "10", "D10", 0)  # retired
    theirs = grid()
    theirs[9] = Row(None, "10", "D10", 0)
    assert jolpica.compare("race", mine, theirs) == []


def test_check_lines(monkeypatch):
    monkeypatch.setattr(jolpica, "ours", lambda data, s, r: {"race": grid(), "sprint": grid()})
    monkeypatch.setattr(jolpica, "fetch", lambda s, r, session: grid() if session == "race" else None)
    res = jolpica.check(Path("."), 2026, 4)
    assert res.lines() == ["Jolpica warning: 2026 round 4 sprint: Jolpica has no results yet"]

    monkeypatch.setattr(jolpica, "fetch", lambda s, r, session: grid())
    assert jolpica.check(Path("."), 2026, 4).lines() == [
        "Jolpica check: 2026 round 4 sprint and race match (top 10 and points)"
    ]


def test_network_trouble_is_a_warning(monkeypatch):
    monkeypatch.setattr(jolpica, "ours", lambda data, s, r: {"race": grid()})

    def down(*a):
        raise OSError("timed out")

    monkeypatch.setattr(jolpica, "fetch", down)
    assert jolpica.check(Path("."), 2026, 23).lines() == [
        "Jolpica warning: 2026 round 23 race: couldn't read Jolpica (OSError: timed out)"
    ]


def test_update_never_fails_on_the_check(monkeypatch):
    def broken(data):
        raise KeyError("last_race")

    monkeypatch.setattr(update.jolpica, "check", broken)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert update.jolpica_lines(Path(".")) == ["Jolpica warning: check didn't run (KeyError: 'last_race')"]
