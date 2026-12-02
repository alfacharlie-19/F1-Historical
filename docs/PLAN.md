# F1 historical dashboard: plan

Written 1 December 2026, revised 2 December 2026. **Status: source, stack and Indy 500 handling approved; eras cut to 9. The build happens separately in Claude Code.** The working copy of this plan is a Claude Doc; this file is a snapshot of it.

Use F1DB as the single source of record, build everything in a small Python + DuckDB pipeline, and publish precomputed JSON to a static site on GitHub Pages. Total cost is $0 a month. The whole dataset is a few megabytes, so BigQuery, DuckDB-WASM and any server are more machinery than this needs.

- **Data:** [F1DB](https://github.com/f1db/f1db) for the 1950 backfill and for updates (it publishes a new release after every race, CC BY 4.0). Jolpica is the cross-check and the fallback when F1DB is slow. OpenF1 and FastF1 aren't needed.
- **Points:** recompute every season from a points-rules config, then diff against the official standings stored in F1DB. Any mismatch fails the build.
- **Updates:** a scheduled GitHub Action checks for a new F1DB release, rebuilds the whole dataset (it takes seconds), validates, and redeploys. Late penalties are handled for free because nothing is incremental.
- **Front end:** Vite + Svelte + Observable Plot reading static JSON. It can be swapped later without touching the pipeline.

The all-time era filter doesn't need in-browser SQL. A per-driver, per-season stats table is about 3,500 rows, and plain JavaScript can sum any year range instantly.

## 1. Data sources

F1DB is the best fit for both jobs: it covers 1950 to now in one downloadable SQLite file and already separates qualifying from starting grid.

| Source | Status (checked 1 Dec 2026) | Coverage | Limits | Licence | Role here |
| --- | --- | --- | --- | --- | --- |
| [F1DB](https://github.com/f1db/f1db) | Active. Releases are versioned by round (e.g. v2026.8.2) and published "as soon as possible after every race" | All championship seasons 1950 to present: qualifying, pre-qualifying, starting grid, race, sprint, sprint grid, fastest laps, pit stops, driver and constructor standings, `sharedCar` flag, entrants/chassis/engines | None. It's a file download (SQLite, CSV, JSON, SQL dumps) | CC BY 4.0, commercial use allowed with attribution | **Backfill and ongoing updates** |
| [Jolpica](https://github.com/jolpica/jolpica-f1) | Active, volunteer-run, Ergast-compatible routes at `api.jolpi.ca/ergast/f1/`. Hosting costs about $45/month on donations | Ergast's historical range (docs don't state a start year). Results, qualifying, sprint, laps, pit stops, standings | 4 req/s burst, 500 req/hour, and the docs say limits "will decrease". Custom User-Agent required. CSV dumps free 14 days after upload | CC BY-NC-SA 4.0, non-commercial only. No uptime guarantee | **Cross-check and fallback** for the latest round |
| [OpenF1](https://openf1.org) | Active. Free historical tier needs no key; live data is €9.90/month | 2023 onward only. Has session results and starting grid; championship endpoints are labelled beta | 3 req/s, 30 req/min free | CC BY-NC-SA 4.0, unofficial | Not used |
| [FastF1](https://github.com/theOehrly/Fast-F1) | Active Python library (v3.10.0 latest). Not a data source itself | Results come from Jolpica; timing and telemetry from F1 live timing, roughly 2018 onward | F1 started requiring authentication on its data APIs in Oct 2026, so FastF1 now needs an F1TV Access login for timing data | MIT library; data terms are the upstream ones | Not used |

Data caveats handled in the pipeline:

- **Non-championship races** aren't in F1DB or Jolpica, so they can't be counted by accident. The README will say so.
- **The Indianapolis 500** (1950-1960) is in both, because it was a World Championship round for drivers. It will be tagged `is_indy500` and counted by default, with a site-wide toggle to exclude it. It never counted for constructors (1958-1960).

The APIs couldn't be called directly from the planning environment (its network proxy blocks those hosts), so the status column comes from each project's own docs and release pages. Phase 1 starts by downloading F1DB and confirming row counts.

## 2. Data volume

About 190,000 rows across the tables we need, and 3-5 MB once trimmed to what the site publishes. These are real counts from the F1DB release downloaded on 2 December 2026, which already includes the Qatar GP (round 22, 29 November). The full F1DB file is 74 MB uncompressed (16 MB zipped) because it carries practice, warm-up and other data we won't publish.

| F1DB table | Rows, 1950-2026 R22 |
| --- | --- |
| Races | 1,172 |
| Race results | 27,775 |
| Qualifying (final classification) | 27,192 |
| Starting grid | 26,012 |
| Fastest laps (every driver's best lap) | 17,322 |
| Driver standings per round | 21,710 |
| Constructor standings per round | 10,731 |
| Sprint results / sprint grid / sprint qualifying | 612 / 611 / 488 |
| Pre-qualifying | 647 |
| Season entrant-driver links | 3,886 |
| Drivers / constructors / circuits | 921 / 187 / 78 |

Lap-level data and pit stops (22,831 rows) are left out; none of the views need them. F1DB's per-round driver standings appear to list only drivers with points, which is fine for validation; the site's own standings will include everyone.

## 3. Storage and hosting

Recommendation: a plain static site on GitHub Pages, fed by JSON files that the pipeline precomputes.

| Setup | Cost | Maintenance | How updates work | Performance at this size |
| --- | --- | --- | --- | --- |
| **Static site (Vite + Svelte + Observable Plot) on GitHub Pages, precomputed JSON** (recommended) | $0 | Lowest. Dependabot bumps; no runtime | Action rebuilds data, commits JSON, Pages redeploys | Season page loads ~100-300 KB. Instant |
| Same, but Parquet + DuckDB-WASM in the browser | $0 | Low | Same | ~4-7 MB first load, 1-2 s startup. Only worth it for ad-hoc SQL |
| [Observable Framework](https://github.com/observablehq/framework) on Pages | $0 | Low-medium. Still maintained (v1.13.x), hosted deploy deprecated, slow pace | Data loaders at build time | Fast; less control over custom interactivity |
| [Evidence](https://evidence.dev/blog/evidence-core) on Pages | $0 | Medium. Rebuilt as "Evidence Core" in Aug 2026, in flux | SQL files + build | Built for SQL-and-table reports |
| Streamlit Community Cloud | $0 | Medium. Apps sleep when idle, 10-30 s wake | Push to repo | Cold starts hurt a low-traffic site |
| BigQuery + Looker Studio | Pennies | Low infra, but per-round elimination logic is awkward | Load job after each race | Overkill for 150k rows |

The data layer stays independent: the pipeline writes versioned JSON plus a Parquet copy of every table to `data/`, which any front end can read.

### Public repo and search visibility (decided 2 December 2026)

The repo is public, which keeps GitHub Pages and Actions free on a personal account.

- **The site stays out of search results** via `<meta name="robots" content="noindex">` on every page. Anyone with the link can use it. Don't also disallow crawlers in `robots.txt`: a blocked crawler never sees the noindex tag, and the bare URL can still be listed if someone links to it.
- **The repo itself is searchable** on GitHub and can appear in Google. Keep keys and personal notes out of commits.
- **Attribution:** README and site footer credit F1DB (CC BY 4.0) and say the project is unofficial.
- **Scheduled Actions pause after 60 days without repo activity.** The off-season (early December to early March) is about 90 days with no race data, so the update job refreshes a last-checked date in `data/manifest.json` once a month to keep a commit landing. If it pauses anyway, re-enable it in the Actions tab.

## 4. Update pipeline

One GitHub Action rebuilds the entire dataset from the newest F1DB release whenever a new release appears. Late changes need no special handling: a penalty applied on Wednesday is in the next release, and every derived number recomputes from it.

1. **Trigger.** Cron every 6 hours from Sunday evening to Thursday, plus a manual run button. Exits early if the latest F1DB release tag matches `data/manifest.json`.
2. **Fetch.** Download the F1DB SQLite release asset; record version and checksum.
3. **Transform.** Python + DuckDB build the model below and recompute all points from config.
4. **Validate.** The build fails, and nothing deploys, if:
    - recomputed standings differ from F1DB's official standings for any season, except seasons listed in `known_discrepancies.yaml` with a written reason
    - schema checks fail: null keys, more than one winner, duplicate grid or qualifying positions, sprints where the calendar has none
    - (warning only) the latest round's top 10 and points differ from Jolpica
5. **Diff.** Compare with the last published data and write a changelog line per change, used as the commit message.
6. **Publish.** Commit `data/`; GitHub Pages redeploys. On failure the Action opens a GitHub issue.

**When F1DB is slow or wrong:** `overrides.yaml` holds hand-entered corrections (race, driver, field, value, source link), applied on top of F1DB, with a warning once F1DB agrees so stale overrides get removed.

## 5. Points rules, eras and data model

### Points rules config

| Config table | Key | What it holds |
| --- | --- | --- |
| `scoring_scales` | scale_id, position | Points per position, e.g. `s1950` = 8-6-4-3-2, `s2010` = 25-18-15-12-10-8-6-4-2-1, `sprint2022` = 8 down to 1 |
| `season_rules` | season, championship, round_from | Race scale, sprint scale, fastest-lap points and eligibility, shared-drive rule, constructor rule (best car / all cars), Indy counted or not |
| `drop_rules` | season, championship, block | Best N results counted per block of rounds (handles split seasons) |
| `race_adjustments` | race_id, session | Multiplier and reason: half points, 2014 double points, shortened-race scales from 2022 |

Rules to cover:

- **Scale changes:** 1950, 1960, 1961, 1991, 2003, 2010. Constructor scales occasionally differed from drivers' in early years.
- **Fastest lap:** 1 point 1950-1959, ties split (seven drivers shared it at the 1954 British GP). 1 point again 2019-2024 for a top-10 finisher. Dropped from 2025.
- **Dropped scores:** 1950-1990, ending with best 11 of 16 in 1981-1990. 1988 is the classic check.
- **Shared drives:** points split equally through 1957; from 1958 shared cars scored nothing.
- **Constructors:** from 1958; only the best-placed car scored until 1978; Indy 500 never counted.
- **Half points:** 1975 Spain and Austria, 1984 Monaco, 1991 Australia, 2009 Malaysia, 2021 Belgium.
- **Double points:** 2014 Abu Dhabi only.
- **Sprints:** 3-2-1 in 2021, 8 down to 1 from 2022; format changes recorded but don't change scoring.

Validation covers every season. Hand-checked first: 1950, 1954, 1958, 1964, 1976, 1988, 2009, 2014, 2019, 2021, 2026.

### Remaining-points math

Best possible counted total = best-N of (actual results so far plus a maximum score in every remaining round), including sprint, fastest lap and known multipliers. Constructors' maximum is a 1-2 finish (one car's win before 1979). Eliminated when best possible is below the leader's current counted total; clinched when nobody else can reach the leader. Exact ties go to countback and show as "alive only on countback".

### Eras (editable in `eras.csv`)

Cut from 13 to 9. Each boundary is a change big enough to reshuffle the competitive order.

| Era | Years | Boundary reason |
| --- | --- | --- |
| Early years | 1950-1960 | Front-engined cars; 4.5 L, then 2.5 L from 1954. Rear engines take over by 1959-60 |
| 1.5-litre | 1961-1965 | 1.5 L engine formula |
| 3-litre | 1966-1976 | 3.0 L formula; wings arrive 1968 |
| Ground effect and turbo | 1977-1988 | Venturi floors, then flat floors from 1983; turbos until the 1989 ban |
| Naturally aspirated | 1989-2005 | 3.5 L, then 3.0 L V10 from 1995; active aids banned for 1994 |
| V8 | 2006-2013 | 2.4 L V8; 2009 aero reset, KERS and slicks fall inside it |
| Turbo hybrid | 2014-2021 | 1.6 L V6 hybrid power units |
| Ground effect returns | 2022-2025 | Venturi floors, 18-inch wheels |
| 2026 rules | 2026- | New power units, active aero, smaller cars |

### Data model

| Table | Key | Notes |
| --- | --- | --- |
| `core.race` | race_id | season, round, date, circuit_id, grand_prix_id, is_indy500, has_sprint, era_id |
| `core.driver` | driver_id | display name, short name, code, nationality |
| `core.constructor` | constructor_id | name, color |
| `core.entry` | race_id, driver_id, constructor_id | Who drove for whom at each race; mid-season changes and shared cars |
| `core.qualifying` | race_id, driver_id | Qualifying position and times only |
| `core.grid` | race_id, session, driver_id | Starting grid, separate from qualifying; pit-lane starts flagged |
| `core.result` | race_id, session, driver_id | race or sprint; position, status_class (Finished / DNF / DSQ / DNS / NC / DNQ), raw reason, laps, shared_car |
| `core.fastest_lap` | race_id, driver_id | Ties allowed |
| `core.official_standing` | race_id, championship, competitor_id | From F1DB; validation only |
| `config.*` | | Scoring, drop rules, adjustments, eras, team colours |
| `mart.points` | race_id, session, championship, competitor_id | Points scored, counted vs dropped |
| `mart.standings_by_round` | season, round, championship, competitor_id | Cumulative points, position, max available, gap, eliminated / clinched |
| `mart.season_stats` | season, driver_id or constructor_id | Starts, wins, poles, podiums, fastest laps, points, titles |

Team colours live in `team_colors.csv` keyed by constructor and year range. Drivers who switched teams mid-season show one line with markers where the team changed.

## 6. Build order

Each phase lands as its own pull request and ends with something usable.

1. **Data and points engine.** Repo skeleton, F1DB download, core tables, scoring config, standings recomputation, validation report.
2. **Season view.** Static site with year picker, drivers/constructors toggle, race-by-race chart, per-race results.
3. **Remaining-points tracker.** Max available, gap, eliminated / clinched per round.
4. **Automated updates.** The GitHub Action above.
5. **Era and all-time views.** Editable eras, championships, all-time leaders with era and year-range filters.
6. **README and polish.**

## Decisions (2 December 2026)

- F1DB as the main source and the static-site stack: approved.
- Indy 500 (1950-1960) counts by default, matching official records. A toggle can turn it off.
- Eras cut to 9 (section 5).

## Sources

Read 1 December 2026: [F1DB](https://github.com/f1db/f1db), [Jolpica](https://github.com/jolpica/jolpica-f1), [OpenF1](https://openf1.org/docs), [FastF1](https://github.com/theOehrly/Fast-F1) and [v3.9.0 release notes](https://newreleases.io/project/github/theOehrly/Fast-F1/release/v3.9.0), [Observable Framework](https://github.com/observablehq/framework), [Evidence Core](https://evidence.dev/blog/evidence-core).
