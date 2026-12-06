"""The scheduled update's decisions and changelog, on small made-up data folders."""

import copy
import datetime as dt
import json
from pathlib import Path

from pipeline import update


def season(completed: int, leader: str = "kimi-antonelli", pts: int = 427) -> dict:
    races = [
        {"round": r, "name": n, "completed": r <= completed,
         "winner": "kimi-antonelli" if r <= completed else None,
         "winner_team": "mercedes:mercedes" if r <= completed else None}
        for r, n in [(22, "Qatar"), (23, "Abu Dhabi")]
    ]
    comp = lambda i: [{"id": i, "pos": 1, "points": pts}]  # noqa: E731
    return {
        "season": 2026, "rounds_total": 23, "completed": completed, "races": races,
        "drivers": {"kimi-antonelli": {"name": "Kimi Antonelli"},
                    "george-russell": {"name": "George Russell"}},
        "teams": {"mercedes:mercedes": {"name": "Mercedes", "label": "Mercedes"}},
        "standings": {"driver": {"competitors": comp(leader)},
                      "constructor": {"competitors": comp("mercedes:mercedes")}},
    }


def write(root: Path, tag: str, files: dict, **manifest) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for rel, obj in files.items():
        p = root / "site" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj))
    m = {"f1db_version": tag, "built_at": "2026-12-05T19:43:28+00:00", "validation_ok": True, **manifest}
    (root / "manifest.json").write_text(json.dumps(m))
    (root / "validation.json").write_text(json.dumps({"ok": True, "seasons_checked": 150}))
    return root


def race(rnd: int, name: str, **extra) -> dict:
    return {"season": 2026, "round": rnd, "name": name, **extra}


def test_changelog_new_race_and_champions(tmp_path):
    old = write(tmp_path / "old", "v2026.22.0", {
        "index.json": {"built_at": "a", "x": 1},
        "season/2026.json": season(22),
        "race/2026-22.json": race(22, "Qatar"),
        "race/2026-23.json": race(23, "Abu Dhabi"),
        "driver/kimi-antonelli.json": {"wins": 10},
    })
    new = write(tmp_path / "new", "v2026.23.0", {
        "index.json": {"built_at": "b", "x": 1},
        "season/2026.json": season(23, pts=452),
        "race/2026-22.json": race(22, "Qatar"),
        "race/2026-23.json": race(23, "Abu Dhabi", results=[1]),
        "driver/kimi-antonelli.json": {"wins": 11},
    })
    msg = update.changelog(old, new)
    assert msg.splitlines()[0] == "Data update: F1DB v2026.22.0 → v2026.23.0"
    assert "- New result: 2026 round 23, Abu Dhabi, won by Kimi Antonelli (Mercedes)" in msg
    assert "- 2026 Drivers' champion: Kimi Antonelli (452 points)" in msg
    assert "- 2026 Constructors' champion: Mercedes (452 points)" in msg
    assert "- Also changed: 1 driver pages" in msg
    assert "Corrected" not in msg  # the new race isn't a correction; index.json built_at ignored
    assert "- Site files: 0 added, 3 changed, 0 removed" in msg


def test_changelog_correction_and_new_leader(tmp_path):
    files = {"season/2026.json": season(22), "race/2026-22.json": race(22, "Qatar")}
    old = write(tmp_path / "old", "v2026.22.0", files)
    files2 = copy.deepcopy(files)
    files2["season/2026.json"] = season(22, leader="george-russell", pts=430)
    files2["race/2026-22.json"]["results"] = ["penalty"]
    new = write(tmp_path / "new", "v2026.22.1", files2)
    msg = update.changelog(old, new)
    assert "- Corrected: 2026 round 22, Qatar" in msg
    assert "- 2026 Drivers' lead: George Russell (430 points), was Kimi Antonelli" in msg
    assert "New result" not in msg


def test_keepalive_due():
    today = dt.date(2026, 12, 6)
    assert not update.keepalive_due({"last_checked": "2026-11-20"}, today)
    assert update.keepalive_due({"last_checked": "2026-11-01"}, today)
    assert not update.keepalive_due({"built_at": "2026-12-05T19:43:28+00:00"}, today)
    assert update.keepalive_due({}, today)


def run(tmp_path, monkeypatch, *args):
    out = tmp_path / "gh_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    code = update.main(["--data", str(tmp_path / "data"), "--work", str(tmp_path / "work"), *args])
    return code, dict(line.split("=", 1) for line in out.read_text().splitlines())


def test_same_tag_does_nothing(tmp_path, monkeypatch):
    write(tmp_path / "data", "v2026.22.0", {}, last_checked="2026-12-01")
    before = (tmp_path / "data" / "manifest.json").read_text()
    code, out = run(tmp_path, monkeypatch, "--tag", "v2026.22.0", "--today", "2026-12-06")
    assert code == 0 and out["outcome"] == "none"
    assert (tmp_path / "data" / "manifest.json").read_text() == before


def test_keepalive_updates_last_checked(tmp_path, monkeypatch):
    write(tmp_path / "data", "v2026.22.0", {}, last_checked="2026-10-01")
    code, out = run(tmp_path, monkeypatch, "--tag", "v2026.22.0", "--today", "2026-12-06")
    assert code == 0 and out["outcome"] == "keepalive"
    m = json.loads((tmp_path / "data" / "manifest.json").read_text())
    assert m["last_checked"] == "2026-12-06" and m["f1db_version"] == "v2026.22.0"
    assert Path(out["message"]).read_text().startswith("Keepalive: F1DB v2026.22.0")


def test_keepalive_dry_run_leaves_manifest(tmp_path, monkeypatch):
    write(tmp_path / "data", "v2026.22.0", {}, last_checked="2026-10-01")
    before = (tmp_path / "data" / "manifest.json").read_text()
    code, out = run(tmp_path, monkeypatch, "--tag", "v2026.22.0", "--today", "2026-12-06", "--dry-run")
    assert out["outcome"] == "keepalive"
    assert (tmp_path / "data" / "manifest.json").read_text() == before


def test_failed_build_reports_and_leaves_data(tmp_path, monkeypatch):
    write(tmp_path / "data", "v2026.22.0", {})
    monkeypatch.setattr(update.build, "main", lambda argv: 1)
    code, out = run(tmp_path, monkeypatch, "--tag", "v2026.23.0")
    assert code == 1 and out["outcome"] == "failed"
    assert json.loads((tmp_path / "data" / "manifest.json").read_text())["f1db_version"] == "v2026.22.0"


def test_build_error_is_written_for_the_issue(tmp_path, monkeypatch):
    write(tmp_path / "data", "v2026.22.0", {})

    def boom(argv):
        raise RuntimeError("Checksum mismatch")

    monkeypatch.setattr(update.build, "main", boom)
    code, out = run(tmp_path, monkeypatch, "--tag", "v2026.23.0")
    assert code == 1 and out["outcome"] == "failed"
    assert "Checksum mismatch" in (tmp_path / "work" / "error.txt").read_text()
