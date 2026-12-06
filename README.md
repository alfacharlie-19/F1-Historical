# F1 Historical

A historical Formula 1 dashboard: season, era and all-time views, with points calculated under the scoring rules that applied in each season.

**Status:** The data and points engine and nine pages are built: Home, Season, Race, Drivers, Constructors, Eras, All-time, Head-to-head and the Scenario planner, and the site is live at <https://alfacharlie-19.github.io/F1-Historical/> (GitHub Pages, redeployed whenever `main` changes). The plan is in [docs/PLAN.md](docs/PLAN.md) and the page list in [docs/PAGES.md](docs/PAGES.md).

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
| `data/parquet/mart.race_results.parquet` | One row per race, session and driver: qualifying, grid, finish, status, points |
| `data/parquet/mart.season_stats.parquet` | Per season and competitor: starts, wins, poles, podiums, fastest laps, DNFs, final position |
| `data/site/` | JSON the site reads: `index.json`, `season/<year>.json` (with each season's scoring `rules`), `race/<year>-<round>.json`, `drivers.json` and `driver/<id>.json`, `constructors.json` and `constructor/<id>.json`, `eras.json`, `alltime.json` |
| `data/VALIDATION.md`, `data/validation.json` | The comparison with official standings |
| `data/manifest.json` | F1DB version, checksum, last race, build time, and `last_checked` (the scheduled update's keepalive date) |

The build exits non-zero if any season's recomputed standings differ from the official ones, unless the season is listed in `config/known_discrepancies.yaml` with a reason. A full rebuild takes about 20 seconds.

Options: `--tag v2026.22.0` builds a specific release; `--f1db path/to/f1db.db` uses a local file.

Tests: `uv run pytest`. The last test runs the full build when an F1DB download is in `raw/`. The scenario planner's tests run with `npm test` in `site/` and read `data/site/`, so build the data first.

CI (`.github/workflows/ci.yml`) runs on every pull request and push to `main`. It rebuilds the data from the F1DB release named in `data/manifest.json`, runs `pytest` with that download, fails if the committed `data/site/` or `data/VALIDATION.md` differ from the rebuild (other than `built_at`), and runs `npm test` and `npm run build` in `site/`.

## Automatic updates

`.github/workflows/update.yml` keeps `data/` current. It runs at 18:00 UTC on Sunday and every 6 hours from Monday to Thursday, and stops early when the newest F1DB release is the one in `data/manifest.json`. When there's a new release it runs `pipeline.update`, which rebuilds the whole dataset into a work folder and copies it into `data/` only if validation passes. Then the workflow runs `pytest` and the site's tests and build, commits `data/` with a changelog as the commit message, and starts the Pages deploy. If anything fails, nothing is committed and the job opens a GitHub issue (or comments on the one already open).

The changelog ends with a cross-check of the latest round against [Jolpica](https://github.com/jolpica/jolpica-f1) (the Ergast successor): the race and sprint top 10 and every driver's points, matched by car number. Differences are warnings only. Run it by hand with `uv run python -m pipeline.jolpica` (latest round) or `--season 2026 --round 19`.

Run it by hand from the Actions tab ("Update data", then "Run workflow"): tick "Dry run" to build and see the changelog in the run summary without committing, "Force" to rebuild an unchanged release, or give a tag. Locally:

```bash
uv run python -m pipeline.update --dry-run          # build the newest release, print the changelog, leave data/ alone
uv run python -m pipeline.update --force --dry-run  # same, even when data/ is already on the newest release
uv run python -m pipeline.update                    # update data/ for real (then commit it yourself)
```

GitHub pauses scheduled workflows after 60 days with no repository activity. To stop that during the off-season, the job writes today's date to `last_checked` in `data/manifest.json` and commits it whenever 28 days pass without a new release. If the schedule is paused anyway, re-enable it in the Actions tab ("Update data", then "Enable workflow") or with:

```bash
gh workflow enable update.yml
```

The job pushes straight to `main` with the workflow token (its `permissions:` block asks for write access), so if you add branch protection to `main` later, let the Actions bot push. Track maps are not part of it: the F1TV login never goes into this workflow.

## Track maps

Race pages draw the outline of the circuit layout raced that year, from `config/track_maps.json`. The build only reads that file. It's written by a separate script, run by hand when a new circuit or layout appears:

```bash
uv run --group maps python -m fastf1 auth f1tv --authenticate   # F1TV sign-in, lasts about four days
uv run --group maps python -m pipeline.track_maps
```

Layouts raced since 2018 are traced from [FastF1](https://github.com/theOehrly/Fast-F1) position data, which needs an F1TV Access account or higher. Layouts not raced since 2018 use [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) (MIT) when the outline's length matches F1DB's. The script only adds missing layouts; `--redo <layout ids>` draws some again, and `--open-only` skips FastF1. FastF1 is in the optional `maps` dependency group, so CI never installs it. Its cache goes to `raw/fastf1/`. Then rebuild the data.

## Running the site

Needs Node 24. The site is Vite + Svelte + Observable Plot in `site/`, and reads `data/site/` through the `site/public/data` symlink.

```bash
cd site && npm install && npm run dev
```

`npm run build` writes a static build to `site/dist/`. Pushing to `main` deploys it to GitHub Pages through `.github/workflows/pages.yml` (Pages source must be set to "GitHub Actions" in the repo settings). Every page carries `noindex`.

Team colours live in `config/team_colors.csv` (constructor, season range, hex). Constructors without a row get a stable fallback colour. On the site, colours that are too dark or too light for the background are nudged until they reach 3:1 contrast.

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
| `config/team_colors.csv` | Team colour per constructor and season range |
| `config/overrides.yaml` | Hand corrections applied on top of F1DB when it is slow or wrong |
| `config/known_discrepancies.yaml` | Accepted differences from F1DB, each with a reason |
| `config/track_maps.json` | Track outlines per circuit layout (generated, see Track maps) |

## Data attribution

Data from [F1DB](https://github.com/f1db/f1db), licensed CC BY 4.0. Track outlines are traced from Formula 1 timing data through FastF1, or come from [bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) (MIT licence, Copyright (c) 2019-2025 Tomislav Bacinger). This project is unofficial and not associated with Formula 1 companies. Non-championship races aren't in F1DB, so they're never counted. The Indianapolis 500 (1950-1960) counts for the drivers' championship, as it did at the time, and never for constructors.
