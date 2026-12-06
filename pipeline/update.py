"""Scheduled update: rebuild data/ when F1DB publishes a new release.

    uv run python -m pipeline.update                 # update data/ if F1DB has a new release
    uv run python -m pipeline.update --dry-run       # build and print the changelog, change nothing
    uv run python -m pipeline.update --force --tag v2026.22.0 --dry-run

Steps: compare the newest F1DB release tag with data/manifest.json and stop if they
match. Otherwise build the whole dataset into a work folder (pipeline.build, which runs
the validation), and only if it passes, replace data/ with the new build and write a
changelog-style commit message, ending with the Jolpica cross-check of the latest
round (pipeline.jolpica, warning only). With no new release, it refreshes `last_checked` in the
manifest once every KEEPALIVE_DAYS, so the scheduled workflow has something to commit
and GitHub doesn't pause it.

Writes `outcome` (none, keepalive, updated or failed), `tag`, `work` and `message`
to $GITHUB_OUTPUT when that is set. Exits 1 when the build or validation fails.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from . import build, fetch, jolpica

ROOT = Path(__file__).resolve().parent.parent
KEEPALIVE_DAYS = 28
# What pipeline.build writes into its --out folder; all of it is replaced on update.
OUTPUTS = ["parquet", "site", "manifest.json", "validation.json", "VALIDATION.md"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tag", help="F1DB release tag (default: latest)")
    ap.add_argument("--force", action="store_true", help="rebuild even if the tag is unchanged")
    ap.add_argument("--dry-run", action="store_true", help="build and report, but leave data/ alone")
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--raw", type=Path, default=ROOT / "raw")
    ap.add_argument("--work", type=Path, help="folder for the new build (default: a temp folder)")
    ap.add_argument("--no-jolpica", action="store_true", help="skip the Jolpica cross-check")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today(),
                    help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    data: Path = args.data
    manifest = json.loads((data / "manifest.json").read_text())
    current = manifest.get("f1db_version")
    tag = args.tag or fetch.latest_release_tag()
    work: Path = args.work or Path(tempfile.mkdtemp(prefix="f1-update-"))
    work.mkdir(parents=True, exist_ok=True)
    message_file = work / "commit_message.txt"
    outputs = {"tag": tag, "work": str(work), "message": str(message_file)}

    if tag == current and not args.force:
        print(f"F1DB {tag} is already built (data/manifest.json).")
        if keepalive_due(manifest, args.today):
            msg = f"Keepalive: F1DB {tag} still current on {args.today}"
            message_file.write_text(msg + "\n")
            if not args.dry_run:
                manifest["last_checked"] = args.today.isoformat()
                (data / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
            print(msg + (" (dry run, manifest not changed)" if args.dry_run else ""))
            return finish(outputs, "keepalive")
        return finish(outputs, "none")

    print(f"Building F1DB {tag} (data/ has {current}) into {work}")
    new = work / "data"
    if new.exists():
        shutil.rmtree(new)
    try:
        status = build.main(["--tag", tag, "--out", str(new), "--raw", str(args.raw)])
    except Exception as e:  # download, schema or SQL errors: report like a failed validation
        (work / "error.txt").write_text(f"{type(e).__name__}: {e}\n")
        print(f"Build failed: {type(e).__name__}: {e}", file=sys.stderr)
        return finish(outputs, "failed", 1)
    if status != 0:
        print("Validation failed; data/ left unchanged.", file=sys.stderr)
        return finish(outputs, "failed", 1)

    msg = changelog(data, new)
    if not args.no_jolpica:
        msg += "\n" + "\n".join(f"- {line}" for line in jolpica_lines(new))
    message_file.write_text(msg + "\n")
    print("\n" + msg + "\n")
    if args.dry_run:
        print("Dry run: data/ left unchanged.")
    else:
        new_manifest = json.loads((new / "manifest.json").read_text())
        new_manifest["last_checked"] = args.today.isoformat()
        (new / "manifest.json").write_text(json.dumps(new_manifest, indent=2) + "\n")
        replace_outputs(new, data)
        print(f"data/ now holds F1DB {tag}.")
    return finish(outputs, "updated")


def jolpica_lines(new: Path) -> list[str]:
    """The Jolpica cross-check, as changelog lines. Warning only: never stops the update."""
    try:
        lines = jolpica.check(new).lines()
    except Exception as e:
        lines = [f"Jolpica warning: check didn't run ({type(e).__name__}: {e})"]
    if os.environ.get("GITHUB_ACTIONS"):
        for line in lines:
            if line.startswith("Jolpica warning"):
                print(f"::warning title=Jolpica cross-check::{line}")
    return lines


def keepalive_due(manifest: dict, today: dt.date) -> bool:
    last = manifest.get("last_checked") or manifest.get("built_at", "")[:10]
    try:
        return (today - dt.date.fromisoformat(last)).days >= KEEPALIVE_DAYS
    except ValueError:
        return True


def replace_outputs(new: Path, data: Path) -> None:
    for name in OUTPUTS:
        src, dst = new / name, data / name
        if dst.is_dir():
            shutil.rmtree(dst)
        elif dst.exists():
            dst.unlink()
        if src.is_dir():
            shutil.copytree(src, dst)
        elif src.exists():
            shutil.copy2(src, dst)


def finish(outputs: dict, outcome: str, code: int = 0) -> int:
    outputs = {"outcome": outcome, **outputs}
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.writelines(f"{k}={v}\n" for k, v in outputs.items())
    return code


# --- changelog ---------------------------------------------------------------------------


def _load(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def _site_files(site: Path) -> dict[str, Path]:
    return {str(p.relative_to(site)): p for p in sorted(site.rglob("*.json"))}


def _same(a: Path, b: Path, rel: str) -> bool:
    if rel == "index.json":  # built_at changes on every build
        x, y = _load(a), _load(b)
        x.pop("built_at", None), y.pop("built_at", None)
        return x == y
    return a.read_bytes() == b.read_bytes()


def _driver(season: dict, did: str | None) -> str:
    return season["drivers"].get(did, {}).get("name", did) if did else "?"


def _team(season: dict, tid: str | None) -> str:
    t = season["teams"].get(tid, {}) if tid else {}
    return t.get("label") or t.get("name") or tid or "?"


def _points(p) -> str:
    return f"{p:g} point" + ("" if p == 1 else "s")


def changelog(old: Path, new: Path) -> str:
    """Commit message describing what changed between two data/ folders."""
    om, nm = _load(old / "manifest.json") or {}, _load(new / "manifest.json")
    of, nf = _site_files(old / "site"), _site_files(new / "site")
    added = sorted(set(nf) - set(of))
    removed = sorted(set(of) - set(nf))
    changed = sorted(r for r in set(of) & set(nf) if not _same(of[r], nf[r], r))

    if om.get("f1db_version") != nm["f1db_version"]:
        subject = f"Data update: F1DB {om.get('f1db_version')} → {nm['f1db_version']}"
    else:
        subject = f"Data rebuild: F1DB {nm['f1db_version']}"
    lines: list[str] = []
    new_results: set[str] = set()

    for rel in [r for r in changed + added if r.startswith("season/")]:
        ns = _load(nf[rel])
        os_ = _load(of[rel]) if rel in of else None
        old_done = {r["round"] for r in (os_ or {}).get("races", []) if r.get("completed")}
        for race in ns["races"]:
            if race.get("completed") and race["round"] not in old_done:
                new_results.add(f"race/{ns['season']}-{race['round']}.json")
                who = _driver(ns, race.get("winner"))
                team = _team(ns, race.get("winner_team")) if race.get("winner_team") else None
                won = f"won by {who}" + (f" ({team})" if team else "") if race.get("winner") else "no winner"
                lines.append(f"New result: {ns['season']} round {race['round']}, {race['name']}, {won}")
        if os_ is None or os_.get("standings") != ns.get("standings"):
            lines += _standings_lines(ns, os_)
        elif not old_done ^ {r["round"] for r in ns["races"] if r.get("completed")}:
            lines.append(f"Updated: {ns['season']} season page")

    for rel in changed:
        if rel.startswith("race/") and rel not in new_results:
            r = _load(nf[rel])
            lines.append(f"Corrected: {r['season']} round {r['round']}, {r['name']}")
    for rel in removed:
        lines.append(f"Removed: {rel}")

    others = [r for r in changed + added if not r.startswith(("season/", "race/"))]
    groups: dict[str, int] = {}
    for r in others:
        key = r.split("/")[0] + " pages" if "/" in r else r
        groups[key] = groups.get(key, 0) + 1
    if groups:
        lines.append("Also changed: " + ", ".join(
            f"{n} {k}" if k.endswith("pages") else k for k, n in sorted(groups.items())))

    val = _load(new / "validation.json") or {}
    lines.append(
        f"Validation: {'pass' if val.get('ok', nm.get('validation_ok')) else 'FAIL'}"
        + (f", {val['seasons_checked']} season-championships checked" if "seasons_checked" in val else "")
    )
    lines.append(f"Site files: {len(added)} added, {len(changed)} changed, {len(removed)} removed")
    return "\n".join([subject, ""] + [f"- {x}" for x in lines])


def _standings_lines(ns: dict, os_: dict | None) -> list[str]:
    done = ns["completed"] == ns["rounds_total"]
    was_done = bool(os_) and os_["completed"] == os_["rounds_total"]
    out = []
    for champ, label, name in (("driver", "Drivers'", _driver), ("constructor", "Constructors'", _team)):
        comps = ns.get("standings", {}).get(champ, {}).get("competitors") or []
        if not comps:
            continue
        top = comps[0]
        old_comps = ((os_ or {}).get("standings", {}).get(champ, {}) or {}).get("competitors") or []
        old_top = old_comps[0]["id"] if old_comps else None
        who = f"{name(ns, top['id'])} ({_points(top['points'])})"
        if done and not was_done:
            out.append(f"{ns['season']} {label} champion: {who}")
        elif done:
            out.append(f"{ns['season']} {label} standings changed; champion {who}")
        elif old_top and old_top != top["id"]:
            out.append(f"{ns['season']} {label} lead: {who}, was {name(ns, old_top)}")
        else:
            out.append(f"{ns['season']} {label} leader: {who}")
    return out


if __name__ == "__main__":
    sys.exit(main())
