# F1 Historical

A historical Formula 1 dashboard: season, era and all-time views, with points calculated under the scoring rules that applied in each season.

**Status:** Phase 1 (data and points engine) is built. The site comes next. The plan is in [docs/PLAN.md](docs/PLAN.md) and the page list in [docs/PAGES.md](docs/PAGES.md).

## Running the pipeline

Needs [uv](https://docs.astral.sh/uv/). It installs Python 3.13 and the dependencies on first run.

```bash
uv run python -m pipeline.build
```

This downloads the newest [F1DB](https://github.com/f1db/f1db) release into `raw/` (checksum verified, not committed), rebuilds every table, recomputes every season's points from `config/`, checks them against F1DB's official standings, and writes:

| Output | What it is |
| --- | --- |
| `data/parquet/core.*.parquet` | Races, drivers, constructors, circuits, entries, qualifying, grids, results (race and sprint), fastest laps, official standings |
| `data/parquet/mart.points.parquet` | Recomputed points per race, session and competitor, with counted / dropped |
| `data/parquet/mart.standings_by_round.parquet` | Standings after every round: counted and gross points, position, wins |
| `data/VALIDATION.md`, `data/validation.json` | The comparison with official standings |
| `data/manifest.json` | F1DB version, checksum, last race, build time |

The build exits non-zero if any season's recomputed standings differ from the official ones, unless the season is listed in `config/known_discrepancies.yaml` with a reason. A full rebuild takes about 20 seconds.

Options: `--tag v2026.22.0` builds a specific release; `--f1db path/to/f1db.db` uses a local file.

Tests: `uv run pytest`. The last test runs the full build when an F1DB download is in `raw/`.

## Points rules

Every point is recomputed from these files; F1DB's own points are used only to check the result.

| File | What it holds |
| --- | --- |
| `config/scoring_scales.csv` | Points per position for each scale (`s1950`, `s1961`, `s2010`, sprint scales) |
| `config/season_rules.csv` | Per season and championship: race and sprint scale, fastest-lap point, shared-drive rule, best-car-only for constructors, Indy 500, tie-break |
| `config/drop_rules.csv` | Best-N results counted, per block of rounds (split seasons in 1967-1980) |
| `config/race_adjustments.csv` | Half points, 2014 double points |
| `config/result_rulings.csv` | Individual results that score nothing or a fixed amount, with the reason |
| `config/points_penalties.csv` | Points deductions |
| `config/exclusions.csv` | Competitors excluded from a championship |
| `config/eras.csv` | Era boundaries (draft) |
| `config/overrides.yaml` | Hand corrections applied on top of F1DB when it is slow or wrong |
| `config/known_discrepancies.yaml` | Accepted differences from F1DB, each with a reason |

## Data attribution

Data from [F1DB](https://github.com/f1db/f1db), licensed CC BY 4.0. This project is unofficial and not associated with Formula 1 companies. Non-championship races aren't in F1DB, so they're never counted. The Indianapolis 500 (1950-1960) counts for the drivers' championship, as it did at the time, and never for constructors.
