"""Rebuild the whole dataset from an F1DB release.

    uv run python -m pipeline.build                 # newest F1DB release
    uv run python -m pipeline.build --tag v2026.22.0
    uv run python -m pipeline.build --f1db path/to/f1db.db
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import duckdb

from . import config, core, export, fetch, marts, points, validate

ROOT = Path(__file__).resolve().parent.parent
TABLES = [
    "core.race", "core.driver", "core.constructor", "core.constructor_chronology",
    "core.engine_manufacturer", "core.circuit", "core.country", "core.entry",
    "core.qualifying", "core.grid", "core.result", "core.fastest_lap",
    "core.official_standing", "mart.points", "mart.standings_by_round",
    "mart.race_results", "mart.season_stats",
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tag", help="F1DB release tag (default: latest)")
    ap.add_argument("--f1db", type=Path, help="use a local f1db.db instead of downloading")
    ap.add_argument("--out", type=Path, default=ROOT / "data")
    ap.add_argument("--raw", type=Path, default=ROOT / "raw")
    args = ap.parse_args(argv)

    if args.f1db:
        db_path, sha, tag = args.f1db, None, args.tag or "local"
    else:
        tag = args.tag or fetch.latest_release_tag()
        db_path, sha = fetch.download(tag, args.raw)
    print(f"F1DB {tag}: {db_path}")

    cfg = config.load()
    con = duckdb.connect()
    core.build(con, db_path, cfg)
    points.compute(con, cfg)
    report = validate.run(con, cfg)
    marts.build(con)

    out: Path = args.out
    (out / "parquet").mkdir(parents=True, exist_ok=True)
    for t in TABLES:
        con.execute(f"COPY {t} TO '{out / 'parquet' / (t + '.parquet')}' (FORMAT parquet)")

    last = con.execute(
        """
        SELECT season, round, grand_prix_id, date FROM core.race
        WHERE is_completed ORDER BY season DESC, round DESC LIMIT 1
        """
    ).fetchone()
    manifest = {
        "f1db_version": tag,
        "f1db_sha256": sha,
        "last_race": {"season": last[0], "round": last[1], "grand_prix_id": last[2],
                      "date": str(last[3])},
        "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "validation_ok": report.ok,
    }
    # Kept from the previous build: the scheduled update's keepalive date (pipeline.update).
    old_manifest = out / "manifest.json"
    if old_manifest.exists():
        last_checked = json.loads(old_manifest.read_text()).get("last_checked")
        if last_checked:
            manifest["last_checked"] = last_checked
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    export.run(con, out, manifest)
    (out / "validation.json").write_text(json.dumps(report.to_dict(), indent=2) + "\n")
    (out / "VALIDATION.md").write_text(render_markdown(report, tag))

    print(summary(report))
    return 0 if report.ok else 1


def summary(rep: validate.Report) -> str:
    bad = rep.unexpected
    lines = [
        f"Seasons checked: {len(rep.checked)}",
        f"Unexpected mismatches: {len(bad)}",
        f"Known discrepancies: {sum(1 for k in rep.known if rep.seasons.get(k))}",
        f"Schema errors: {len(rep.schema_errors)}",
        f"Tie-order warnings (equal points, different order): {len(rep.tie_order)}",
    ]
    for (season, champ), msgs in sorted(bad.items()):
        lines.append(f"  {season} {champ}: {len(msgs)} issue(s), e.g. {msgs[0]}")
    lines += [f"  schema: {e}" for e in rep.schema_errors[:20]]
    return "\n".join(lines)


def render_markdown(rep: validate.Report, tag: str) -> str:
    d = rep.to_dict()
    out = [
        "# Validation report",
        "",
        f"F1DB {tag}. Recomputed points compared with F1DB's official standings "
        f"for {d['seasons_checked']} season-championships.",
        "",
        f"**Result: {'pass' if d['ok'] else 'FAIL'}**",
        "",
    ]
    if d["mismatched_seasons"]:
        out += ["| Season | Championship | Status | Reason / first issue |", "| --- | --- | --- | --- |"]
        for s in d["mismatched_seasons"]:
            note = s["reason"] or s["issues"][0]
            out.append(f"| {s['season']} | {s['championship']} | {s['status']} | {note} |")
        out.append("")
    else:
        out += ["Every season matches the official standings.", ""]
    if d["stale_known_discrepancies"]:
        out += ["Known discrepancies that now match (remove them from the config):", ""]
        out += [f"- {s['season']} {s['championship']}" for s in d["stale_known_discrepancies"]]
        out.append("")
    if d["tie_order_warnings"]:
        out += [
            "Tie-order warnings: these competitors have the official points but sit in a different "
            "place among drivers or teams on equal points. F1DB does not break ties the same way "
            "in every season; this pipeline uses countback (see `countback` in season_rules.csv).",
            "",
        ] + [f"- {w}" for w in d["tie_order_warnings"]] + [""]
    if d["schema_errors"]:
        out += ["Schema errors:", ""] + [f"- {e}" for e in d["schema_errors"]] + [""]
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
