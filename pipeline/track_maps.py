"""Draw a track outline for every F1DB circuit layout we can, into config/track_maps.json.

This is a separate, occasional step: run it when a new circuit or layout appears. The regular
build only reads the committed file, so neither FastF1 nor an F1TV login is needed in CI.

    uv run --group maps python -m fastf1 auth f1tv --authenticate   # sign in (lasts ~4 days)
    uv run --group maps python -m pipeline.track_maps               # add missing layouts
    uv run --group maps python -m pipeline.track_maps --redo monaco-6,bahrain-3
    uv run python -m pipeline.track_maps --open-only                # no FastF1, no login

Two sources, one outline per F1DB layout (`circuit_layout_id`):

- FastF1: every layout raced since 2018 is traced from the position data of the fastest
  qualifying lap at the latest race on it, turned by FastF1's map rotation. Its first point
  is the start/finish line. These outlines also serve older races on the same layout.
- bacinger/f1-circuits (MIT, pinned commit): GeoJSON outlines of each circuit's current
  layout, used only for layouts FastF1 can't cover, and only when the outline's length
  matches the F1DB layout closely. Drawn north-up.

Every outline is checked against F1DB's layout length before it is kept.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "config" / "track_maps.json"

OPEN_REPO = "bacinger/f1-circuits"
OPEN_COMMIT = "fda4a2f74728fa033c81ba8d3b628966a4a095d2"
OPEN_URL = f"https://raw.githubusercontent.com/{OPEN_REPO}/{OPEN_COMMIT}/f1-circuits.geojson"
OPEN_COPYRIGHT = "Copyright (c) 2019-2025 Tomislav Bacinger"

# bacinger outline id -> F1DB circuit id
OPEN_CIRCUITS = {
    "ae-2009": "yas-marina", "ar-1952": "buenos-aires", "at-1969": "spielberg",
    "au-1953": "melbourne", "az-2016": "baku", "be-1925": "spa-francorchamps",
    "bh-2002": "bahrain", "br-1940": "interlagos", "br-1977": "jacarepagua",
    "ca-1978": "montreal", "cn-2004": "shanghai", "de-1927": "nurburgring",
    "de-1932": "hockenheimring", "es-1991": "catalunya", "es-2026": "madring",
    "fr-1960": "magny-cours", "fr-1969": "paul-ricard", "gb-1948": "silverstone",
    "hu-1986": "hungaroring", "it-1914": "mugello", "it-1922": "monza", "it-1953": "imola",
    "jp-1962": "suzuka", "mc-1929": "monaco", "mx-1962": "mexico-city", "my-1999": "sepang",
    "nl-1948": "zandvoort", "pt-1972": "estoril", "pt-2008": "portimao", "qa-2004": "lusail",
    "ru-2014": "sirius", "sa-2021": "jeddah", "sg-2008": "marina-bay", "tr-2005": "istanbul",
    "us-1909": "indianapolis", "us-1956": "watkins-glen", "us-2012": "austin",
    "us-2022": "miami", "us-2023": "las-vegas", "za-1961": "kyalami",
}

FASTF1_FROM = 2018
SIZE = 1000          # longest side of an outline, in drawing units
SIMPLIFY = 1.5       # Douglas-Peucker tolerance, in drawing units
OPEN_MATCH = 0.006   # open outline length must be within 0.6% of the F1DB layout
TRACE_MATCH = 0.06   # a traced lap must be within 6% of the F1DB layout length


# ---------- geometry ----------

def _rotate(pts, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def _length(pts) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def _simplify(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = pts[i], pts[j]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        best, idx = 0.0, None
        for k in range(i + 1, j):
            x0, y0 = pts[k]
            # A closed loop starts and ends on the same point: measure from that point.
            d = (abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / norm if norm > 1e-9
                 else math.dist(pts[k], pts[i]))
            if d > best:
                best, idx = d, k
        if idx is not None and best > tol:
            keep[idx] = True
            stack += [(i, idx), (idx, j)]
    return [p for p, k in zip(pts, keep) if k]


def outline(pts, start=False) -> dict:
    """Scale points (y up) to a SIZE box with y down, and encode them as an SVG path.

    With start=True the first point is the start/finish line, and `start` and `dir` give
    its position and the unit direction of travel there."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y1 = min(xs), max(ys)
    scale = SIZE / max(max(xs) - x0, y1 - min(ys))
    drawn = [((x - x0) * scale, (y1 - y) * scale) for x, y in pts]
    simple = _simplify(drawn, SIMPLIFY)
    d = "M" + "L".join(f"{round(x)} {round(y)}" for x, y in simple) + "Z"
    out = {
        "view": [round(max(p[0] for p in drawn)), round(max(p[1] for p in drawn))],
        "d": d,
    }
    if start:
        (sx, sy), ahead = drawn[0], next(p for p in drawn[1:] if math.dist(p, drawn[0]) > 8)
        n = math.dist(ahead, (sx, sy))
        out["start"] = [round(sx), round(sy)]
        out["dir"] = [round((ahead[0] - sx) / n, 3), round((ahead[1] - sy) / n, 3)]
    return out


# ---------- F1DB ----------

def layouts(db: Path) -> dict[str, dict]:
    con = sqlite3.connect(db)
    rows = con.execute(
        """
        SELECT l.id, l.circuit_id, l.length, count(r.id), max(r.year)
        FROM circuit_layout l JOIN race r ON r.circuit_layout_id = l.id
        GROUP BY 1, 2, 3
        """
    ).fetchall()
    out = {lid: {"circuit": cid, "length_m": length * 1000, "races": n, "last": last}
           for lid, cid, length, n, last in rows}
    for lid, year, rnd, date, name in con.execute(
        """
        SELECT r.circuit_layout_id, r.year, r.round, r.date, gp.name
        FROM race r JOIN grand_prix gp ON gp.id = r.grand_prix_id
        WHERE r.year >= ? AND EXISTS (SELECT 1 FROM race_result x WHERE x.race_id = r.id)
        ORDER BY r.year, r.round
        """,
        (FASTF1_FROM,),
    ):
        out[lid]["trace"] = {"year": year, "round": rnd, "date": date, "name": name}
    return out


# ---------- FastF1 ----------

def _signed_in() -> bool:
    try:
        from fastf1.internals.f1account import token_manager
    except ImportError:
        return True  # older layout of FastF1 internals: let FastF1 handle it
    token = token_manager.get_stored()
    return token is not None and token.is_valid()


def trace(layout: dict) -> dict:
    import fastf1
    import pandas as pd

    t = layout["trace"]
    last_err = None
    for kind in ("Q", "R"):
        try:
            session = fastf1.get_session(t["year"], t["round"], kind)
        except ValueError as e:
            last_err = e
            continue
        event_day = pd.Timestamp(session.event["EventDate"]).date()
        f1db_day = pd.Timestamp(t["date"]).date()
        if abs((event_day - f1db_day).days) > 3:
            raise RuntimeError(
                f"FastF1 round {t['round']} of {t['year']} is {session.event['EventName']} "
                f"on {event_day}, but F1DB has {t['name']} on {f1db_day}")
        session.load(laps=True, telemetry=True, weather=False, messages=False)
        lap = session.laps.pick_fastest()
        if lap is None:
            last_err = RuntimeError(f"no timed lap in {kind}")
            continue
        pos = lap.get_pos_data()
        pts = list(zip(pos["X"].astype(float), pos["Y"].astype(float)))
        traced_m = _length(pts) / 10  # FastF1 positions are in 1/10 m
        off = abs(traced_m - layout["length_m"]) / layout["length_m"]
        if off > TRACE_MATCH:
            last_err = RuntimeError(
                f"{kind} lap traces {traced_m:.0f} m, F1DB layout is {layout['length_m']:.0f} m")
            continue
        rotation = 0.0
        circuit = session.get_circuit_info()
        if circuit is not None:
            rotation = float(circuit.rotation)
        label = "qualifying" if kind == "Q" else "race"
        return {"source": "fastf1", "from": f"{t['year']} {t['name']} Grand Prix {label}",
                **outline(_rotate(pts, rotation), start=True)}
    raise RuntimeError(str(last_err))


# ---------- open outlines ----------

def open_outlines(lays: dict[str, dict]) -> dict[str, dict]:
    req = urllib.request.Request(OPEN_URL, headers={"User-Agent": "f1-historical-pipeline"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        features = json.load(resp)["features"]
    by_circuit: dict[str, list[tuple[str, dict]]] = {}
    for lid, info in lays.items():
        by_circuit.setdefault(info["circuit"], []).append((lid, info))
    out = {}
    for f in features:
        p = f["properties"]
        cid = OPEN_CIRCUITS.get(p["id"])
        if cid is None:
            print(f"  open outline {p['id']} ({p['Name']}) has no F1DB circuit: add it to OPEN_CIRCUITS")
            continue
        lid, info = min(by_circuit[cid], key=lambda li: abs(li[1]["length_m"] - p["length"]))
        if abs(info["length_m"] - p["length"]) / info["length_m"] > OPEN_MATCH:
            continue
        coords = f["geometry"]["coordinates"]
        lat0 = math.radians(sum(c[1] for c in coords) / len(coords))
        pts = [(lon * math.cos(lat0), lat) for lon, lat in coords]
        out[lid] = {"source": "open", "from": f"{OPEN_REPO} {p['id']}", **outline(pts)}
    return out


# ---------- main ----------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--f1db", type=Path,
                    help="f1db.db to read layouts from (default: the release in data/manifest.json)")
    ap.add_argument("--redo", default="", help="comma-separated layout ids to draw again")
    ap.add_argument("--open-only", action="store_true", help="skip FastF1 (no login needed)")
    args = ap.parse_args(argv)

    tag = json.loads((ROOT / "data" / "manifest.json").read_text())["f1db_version"]
    db = args.f1db or ROOT / "raw" / tag / "f1db.db"
    if not db.exists():
        print(f"No F1DB download at {db}. Run the build first, or pass --f1db.")
        return 2
    lays = layouts(db)
    current = json.loads(OUT.read_text())["layouts"] if OUT.exists() else {}
    redo = {x.strip() for x in args.redo.split(",") if x.strip()}
    unknown = redo - lays.keys()
    if unknown:
        print(f"Unknown layout ids: {', '.join(sorted(unknown))}")
        return 2
    maps = {k: v for k, v in current.items() if k in lays and k not in redo}

    failed: list[str] = []
    todo = sorted(lid for lid, info in lays.items() if "trace" in info and lid not in maps)
    if todo and not args.open_only:
        if not _signed_in():
            print("FastF1 needs a valid F1TV sign-in. Run this, then try again:\n\n"
                  "  uv run --group maps python -m fastf1 auth f1tv --authenticate\n")
            return 2
        import fastf1
        cache = ROOT / "raw" / "fastf1"
        cache.mkdir(parents=True, exist_ok=True)
        fastf1.Cache.enable_cache(str(cache))
        fastf1.set_log_level("WARNING")
        for lid in todo:
            print(f"  tracing {lid} from {lays[lid]['trace']['year']} {lays[lid]['trace']['name']}")
            try:
                maps[lid] = trace(lays[lid])
            except Exception as e:  # keep going; report at the end
                failed.append(f"{lid}: {e}")

    # Open outlines only fill layouts FastF1 can't trace (not raced since 2018).
    for lid, m in open_outlines(lays).items():
        if lid not in maps and "trace" not in lays[lid]:
            maps[lid] = m

    OUT.write_text(json.dumps({
        "about": "Track outlines per F1DB circuit layout, written by pipeline/track_maps.py. "
                 "Coordinates are SVG units, y down, longest side 1000.",
        "sources": {
            "fastf1": "Position data from Formula 1 live timing via FastF1 (MIT), "
                      "fastest lap of the session named in `from`, rotated by FastF1's map rotation.",
            "open": f"{OPEN_REPO} at {OPEN_COMMIT}, MIT licence, {OPEN_COPYRIGHT}. North up.",
        },
        "layouts": dict(sorted(maps.items())),
    }, indent=1) + "\n")

    races = sum(lays[k]["races"] for k in maps)
    total = sum(v["races"] for v in lays.values())
    print(f"{len(maps)} of {len(lays)} layouts have an outline, covering {races} of {total} races.")
    by_src = {s: sum(1 for m in maps.values() if m["source"] == s) for s in ("fastf1", "open")}
    print(f"  FastF1: {by_src['fastf1']}, open outlines: {by_src['open']}")
    missing = [lid for lid in sorted(lays) if "trace" in lays[lid] and lid not in maps]
    if missing:
        print(f"  Raced since {FASTF1_FROM} but no outline: {', '.join(missing)}")
    for f in failed:
        print(f"  failed {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
