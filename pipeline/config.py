"""Load the hand-maintained config files in config/."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def _rows(name: str, config_dir: Path) -> list[dict[str, str]]:
    with open(config_dir / name, newline="") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def _yaml(name: str, config_dir: Path) -> list:
    with open(config_dir / name) as f:
        return yaml.safe_load(f) or []


@dataclass(frozen=True)
class SeasonRule:
    championship: str
    race_scale: str
    sprint_scale: str | None
    fastest_lap_points: float
    fastest_lap_rule: str | None  # "any" | "top10" | None
    shared_drive: str  # "split" | "none"
    cars_scoring: str  # "all" | "best"
    count_indy500: bool
    countback: str  # "scoring" (points-paying finishes only) | "all"


@dataclass(frozen=True)
class DropBlock:
    round_from: int
    round_to: int
    best_n: int


@dataclass(frozen=True)
class Adjustment:
    multiplier: float
    fastest_lap: float | None  # override for fastest-lap points; None = season default
    reason: str


RULINGS = {"ineligible_pass_down", "ineligible_no_pass", "fixed_points", "no_fastest_lap"}


@dataclass(frozen=True)
class Ruling:
    ruling: str
    points: float | None
    reason: str


@dataclass
class Config:
    scales: dict[str, dict[int, float]]
    season_rules: dict[tuple[int, str], SeasonRule]
    drop_rules: dict[tuple[int, str], list[DropBlock]]
    adjustments: dict[tuple[int, int, str], tuple[str, Adjustment]]
    exclusions: dict[tuple[int, str, str], str]
    # (season, round, session, driver_id, position_text) -> ruling
    rulings: dict[tuple[int, int, str, str, str], "Ruling"]
    # (season, championship) -> [(round, competitor_id, points, reason)]
    penalties: dict[tuple[int, str], list[tuple[int, str, float, str]]]
    eras: list[dict[str, str]]
    known_discrepancies: list[dict]
    overrides: list[dict] = field(default_factory=list)

    def rule(self, season: int, championship: str) -> SeasonRule | None:
        return self.season_rules.get((season, championship))

    def era_for(self, season: int) -> str | None:
        for era in self.eras:
            if int(era["season_from"]) <= season <= int(era["season_to"]):
                return era["era_id"]
        return None


def load(config_dir: Path = CONFIG_DIR, last_season: int = 2099) -> Config:
    scales: dict[str, dict[int, float]] = {}
    for r in _rows("scoring_scales.csv", config_dir):
        scales.setdefault(r["scale_id"], {})[int(r["position"])] = float(r["points"])

    season_rules: dict[tuple[int, str], SeasonRule] = {}
    for r in _rows("season_rules.csv", config_dir):
        for season in range(int(r["season_from"]), min(int(r["season_to"]), last_season) + 1):
            key = (season, r["championship"])
            if key in season_rules:
                raise ValueError(f"season_rules.csv: overlapping rows for {key}")
            for scale in (r["race_scale"], r["sprint_scale"]):
                if scale and scale not in scales:
                    raise ValueError(f"season_rules.csv: unknown scale {scale!r}")
            season_rules[key] = SeasonRule(
                championship=r["championship"],
                race_scale=r["race_scale"],
                sprint_scale=r["sprint_scale"] or None,
                fastest_lap_points=float(r["fastest_lap_points"] or 0),
                fastest_lap_rule=r["fastest_lap_rule"] or None,
                shared_drive=r["shared_drive"],
                cars_scoring=r["cars_scoring"],
                count_indy500=r["count_indy500"].lower() == "true",
                countback=r["countback"],
            )

    drop_rules: dict[tuple[int, str], list[DropBlock]] = {}
    for r in _rows("drop_rules.csv", config_dir):
        drop_rules.setdefault((int(r["season"]), r["championship"]), []).append(
            DropBlock(int(r["round_from"]), int(r["round_to"]), int(r["best_n"]))
        )

    adjustments = {}
    for r in _rows("race_adjustments.csv", config_dir):
        adjustments[(int(r["season"]), int(r["round"]), r["session"])] = (
            r["grand_prix_id"],
            Adjustment(
                multiplier=float(r["multiplier"]),
                fastest_lap=float(r["fastest_lap"]) if r["fastest_lap"] else None,
                reason=r["reason"],
            ),
        )

    exclusions = {
        (int(r["season"]), r["championship"], r["competitor_id"]): r["reason"]
        for r in _rows("exclusions.csv", config_dir)
    }

    rulings = {}
    for r in _rows("result_rulings.csv", config_dir):
        if r["ruling"] not in RULINGS:
            raise ValueError(f"result_rulings.csv: unknown ruling {r['ruling']!r}")
        key = (int(r["season"]), int(r["round"]), r["session"], r["driver_id"], r["position_text"])
        rulings[key] = Ruling(r["ruling"], float(r["points"]) if r["points"] else None, r["reason"])

    penalties: dict[tuple[int, str], list[tuple[int, str, float, str]]] = {}
    for r in _rows("points_penalties.csv", config_dir):
        penalties.setdefault((int(r["season"]), r["championship"]), []).append(
            (int(r["round"]), r["competitor_id"], float(r["points"]), r["reason"])
        )

    return Config(
        scales=scales,
        season_rules=season_rules,
        drop_rules=drop_rules,
        adjustments=adjustments,
        exclusions=exclusions,
        rulings=rulings,
        penalties=penalties,
        eras=_rows("eras.csv", config_dir),
        known_discrepancies=_yaml("known_discrepancies.yaml", config_dir),
        overrides=_yaml("overrides.yaml", config_dir),
    )


def team_colors(config_dir: Path = CONFIG_DIR) -> list[dict]:
    """team_colors.csv rows: constructor_id, season_from, season_to, hex."""
    out = []
    for r in _rows("team_colors.csv", config_dir):
        if not r["hex"].startswith("#") or len(r["hex"]) != 7:
            raise ValueError(f"team_colors.csv: bad hex {r['hex']!r} for {r['constructor_id']}")
        out.append({"constructor_id": r["constructor_id"], "season_from": int(r["season_from"]),
                    "season_to": int(r["season_to"]), "hex": r["hex"].upper()})
    return out


def track_maps(config_dir: Path = CONFIG_DIR) -> dict[str, dict]:
    """Outlines per F1DB circuit layout, from track_maps.json (written by pipeline/track_maps.py)."""
    path = config_dir / "track_maps.json"
    if not path.exists():
        return {}
    layouts = json.loads(path.read_text())["layouts"]
    for lid, m in layouts.items():
        if m.get("source") not in ("fastf1", "open") or not m.get("d") or len(m.get("view", [])) != 2:
            raise ValueError(f"track_maps.json: bad outline for {lid}")
    return layouts
